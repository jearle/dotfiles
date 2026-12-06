"""Unit tests for the Pino-style dotfiles logger."""

from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path

_DOTFILES_ROOT = Path(__file__).resolve().parent.parent.parent
_LIB_DIR = _DOTFILES_ROOT / "dot_local" / "lib"
if str(_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(_LIB_DIR))

from logger._constants import (  # noqa: E402
    LEVEL_INFO,
    LEVEL_WARN,
    LOG_FORMAT_JSON,
    LOG_FORMAT_PRETTY,
    LOG_REDACT_CENSOR,
)
from logger._logger import create_logger  # noqa: E402
from logger._run_logged_operation import run_logged_operation  # noqa: E402


class LoggerTests(unittest.TestCase):
    def test_emits_pino_json_and_filters_by_level(self) -> None:
        buf = io.StringIO()
        log = create_logger(
            name="burn",
            level="info",
            stream=buf,
            fmt=LOG_FORMAT_JSON,
            now_ms=lambda: 1700000000000,
        )
        log.debug("skipped debug")
        log.info("disk unmounted", targetDevice="/dev/disk4", durationMs=12)

        lines = buf.getvalue().strip().splitlines()
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(record["level"], LEVEL_INFO)
        self.assertEqual(record["time"], 1700000000000)
        self.assertEqual(record["name"], "burn")
        self.assertEqual(record["msg"], "disk unmounted")
        self.assertEqual(record["targetDevice"], "/dev/disk4")
        self.assertEqual(record["durationMs"], 12)

    def test_redacts_sensitive_keys_recursively(self) -> None:
        buf = io.StringIO()
        log = create_logger(name="vpn", level="info", stream=buf, fmt=LOG_FORMAT_JSON)
        log.warn("auth check", token="secret-123", nested={"password": "pw", "safe": "ok"})
        record = json.loads(buf.getvalue().strip())
        self.assertEqual(record["level"], LEVEL_WARN)
        self.assertEqual(record["token"], LOG_REDACT_CENSOR)
        self.assertEqual(record["nested"]["password"], LOG_REDACT_CENSOR)
        self.assertEqual(record["nested"]["safe"], "ok")

    def test_child_and_pretty_format(self) -> None:
        buf = io.StringIO()
        log = create_logger(
            name="burn",
            level="info",
            stream=buf,
            fmt=LOG_FORMAT_PRETTY,
            now_ms=lambda: 1700000000000,
        )
        child = log.child(operation="burn", operationId="op-1")
        child.info("hello", step="unmount")
        line = buf.getvalue().strip()
        self.assertIn("INFO (burn): hello", line)
        self.assertIn("operation=burn", line)
        self.assertIn("operationId=op-1", line)
        self.assertIn("step=unmount", line)

    def test_run_logged_operation_logs_start_finish_and_failure(self) -> None:
        buf = io.StringIO()
        log = create_logger(name="burn", level="info", stream=buf, fmt=LOG_FORMAT_JSON)
        value = run_logged_operation(
            logger=log,
            name="burn",
            operation_id="op-42",
            work=lambda op_log: (op_log.info("working"), 99)[1],
        )
        self.assertEqual(value, 99)
        records = [json.loads(line) for line in buf.getvalue().strip().splitlines()]
        self.assertEqual([r["msg"] for r in records], ["operation started", "working", "operation finished"])
        self.assertEqual(records[0]["operationId"], "op-42")
        self.assertIn("durationMs", records[2])

        buf_err = io.StringIO()
        log_err = create_logger(name="burn", level="info", stream=buf_err, fmt=LOG_FORMAT_JSON)
        with self.assertRaises(RuntimeError):
            run_logged_operation(
                logger=log_err,
                name="burn",
                operation_id="op-99",
                work=lambda _log: (_ for _ in ()).throw(RuntimeError("boom")),
            )
        err_records = [json.loads(line) for line in buf_err.getvalue().strip().splitlines()]
        self.assertEqual(err_records[-1]["msg"], "operation failed")
        self.assertEqual(err_records[-1]["err"], "boom")
        self.assertIn("durationMs", err_records[-1])


if __name__ == "__main__":
    unittest.main()
