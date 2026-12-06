"""Unit tests for the caligula-driven burn CLI."""

from __future__ import annotations

import io
import json
import plistlib
import sys
import unittest
from pathlib import Path

_DOTFILES_ROOT = Path(__file__).resolve().parent.parent.parent
_LIB_DIR = _DOTFILES_ROOT / "dot_local" / "lib"
if str(_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(_LIB_DIR))

from burn._cli import run_cli  # noqa: E402
from burn._constants import (  # noqa: E402
    ERR_CONFIRMATION_DECLINED,
    ERR_CONFIRMATION_REQUIRED,
    ERR_INTERNAL_DISK_REFUSED,
    ERR_INTERRUPTED,
    ERR_ISO_NOT_FOUND,
    ERR_SHA256_INVALID,
    ERR_SHA256_MISMATCH,
    ERR_TOOL_MISSING,
    ERR_USAGE,
    EXIT_CANCELLED,
    EXIT_FAILURE,
    EXIT_OK,
    EXIT_USAGE,
    LABEL_STATUS_PLANNED,
    LABEL_STATUS_READONLY_ISO9660,
    LABEL_STATUS_STAMPED_IN_ISO,
    PLATFORM_DARWIN,
    PLATFORM_LINUX,
    REPORT_STATUS_BURNED,
    REPORT_STATUS_DRY_RUN,
)
from burn._types import BurnDependencies, CommandResult  # noqa: E402
from logger._constants import LOG_FORMAT_JSON  # noqa: E402
from logger._logger import PinoLogger, create_logger  # noqa: E402


def _test_logger(buf: io.StringIO | None = None) -> PinoLogger:
    return create_logger(name="burn", level="debug", stream=buf if buf is not None else io.StringIO(), fmt=LOG_FORMAT_JSON)

_VALID_SHA = "a" * 64
_OTHER_SHA = "b" * 64


def _plist_xml(data: dict[str, object]) -> str:
    return plistlib.dumps(data).decode("utf-8")


class FakeRunner:
    def __init__(
        self,
        *,
        binaries: dict[str, str],
        capture_responses: dict[tuple[str, ...], CommandResult],
        interactive_exit: int = 0,
    ) -> None:
        self._binaries = dict(binaries)
        self._capture_responses = dict(capture_responses)
        self._interactive_exit = interactive_exit
        self.capture_calls: list[tuple[str, ...]] = []
        self.interactive_calls: list[tuple[str, ...]] = []

    def which(self, *, binary: str) -> str | None:
        return self._binaries.get(binary)

    def run_capture(self, *, argv: tuple[str, ...]) -> CommandResult:
        self.capture_calls.append(argv)
        response = self._capture_responses.get(argv)
        if response is not None:
            return response
        return CommandResult(exit_code=1, stdout="", stderr=f"unexpected command: {argv}")

    def run_interactive(self, *, argv: tuple[str, ...]) -> int:
        self.interactive_calls.append(argv)
        return self._interactive_exit


class FakeFileSystem:
    def __init__(
        self,
        *,
        files: set[Path],
        dirs: set[Path] | None = None,
        sha_map: dict[Path, str] | None = None,
        temp_iso: Path | None = None,
    ) -> None:
        self._files = set(files)
        self._dirs = set(dirs or set())
        self._sha_map = dict(sha_map or {})
        self._temp_iso = temp_iso or Path("/tmp/odva-burn-test.iso")
        self.removed_paths: list[Path] = []

    def is_file(self, *, path: Path) -> bool:
        return path in self._files

    def is_dir(self, *, path: Path) -> bool:
        return path in self._dirs

    def compute_sha256(self, *, path: Path) -> str:
        return self._sha_map[path]

    def make_temp_iso_path(self) -> Path:
        return self._temp_iso

    def remove_file_if_exists(self, *, path: Path) -> None:
        self.removed_paths.append(path)


class FakePrompt:
    def __init__(self, *, answer: str | None) -> None:
        self._answer = answer
        self.messages: list[str] = []

    def read_confirmation(self, *, message: str) -> str | None:
        self.messages.append(message)
        return self._answer


def _darwin_usb_responses(*, volume: str = "/Volumes/SANDISK USB") -> dict[tuple[str, ...], CommandResult]:
    vol_plist = _plist_xml({"ParentWholeDisk": "disk4", "DeviceIdentifier": "disk4s1"})
    disk_plist = _plist_xml(
        {
            "DeviceIdentifier": "disk4",
            "Internal": False,
            "RemovableMediaOrExternalDevice": True,
            "BusProtocol": "USB",
            "MediaName": "SanDisk Ultra",
            "TotalSize": 64_000_000_000,
        }
    )
    return {
        ("diskutil", "info", "-plist", volume): CommandResult(exit_code=0, stdout=vol_plist, stderr=""),
        ("diskutil", "info", "-plist", "/dev/disk4"): CommandResult(exit_code=0, stdout=disk_plist, stderr=""),
        ("diskutil", "unmountDisk", "/dev/disk4"): CommandResult(exit_code=0, stdout="Unmounted", stderr=""),
        ("diskutil", "eject", "/dev/disk4"): CommandResult(exit_code=0, stdout="Ejected", stderr=""),
    }


def _darwin_internal_responses(*, volume: str = "/") -> dict[tuple[str, ...], CommandResult]:
    vol_plist = _plist_xml({"ParentWholeDisk": "disk0", "DeviceIdentifier": "disk0s1"})
    disk_plist = _plist_xml(
        {
            "DeviceIdentifier": "disk0",
            "Internal": True,
            "RemovableMediaOrExternalDevice": False,
            "BusProtocol": "Apple Fabric",
            "MediaName": "APPLE SSD",
            "TotalSize": 1_000_000_000_000,
        }
    )
    return {
        ("diskutil", "info", "-plist", volume): CommandResult(exit_code=0, stdout=vol_plist, stderr=""),
        ("diskutil", "info", "-plist", "/dev/disk0"): CommandResult(exit_code=0, stdout=disk_plist, stderr=""),
    }


class BurnCliTests(unittest.TestCase):
    def test_help_text_and_json_mode(self) -> None:
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=FakeRunner(binaries={}, capture_responses={}),
            fs=FakeFileSystem(files=set()),
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(argv=("--help",), deps=deps, stdout=stdout, stderr=stderr, stdin_is_tty=False)
        self.assertEqual(code, EXIT_OK)
        self.assertIn("--iso", stdout.getvalue())
        self.assertIn("--volume", stdout.getvalue())
        self.assertIn("--name", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")

        json_out = io.StringIO()
        json_err = io.StringIO()
        json_code = run_cli(
            argv=("--json", "--help"),
            deps=deps,
            stdout=json_out,
            stderr=json_err,
            stdin_is_tty=False,
        )
        self.assertEqual(json_code, EXIT_OK)
        payload = json.loads(json_out.getvalue())
        self.assertEqual(payload["status"], "help")
        self.assertIn("--iso", payload["help"])

    def test_rejects_positional_args_and_honors_json_on_usage_error(self) -> None:
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=FakeRunner(binaries={}, capture_responses={}),
            fs=FakeFileSystem(files=set()),
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(
            argv=("debian.iso", "--json"),
            deps=deps,
            stdout=stdout,
            stderr=stderr,
            stdin_is_tty=False,
        )
        self.assertEqual(code, EXIT_USAGE)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["code"], ERR_USAGE)
        self.assertIn("positional", payload["message"])

    def test_rejects_invalid_sha256_before_disk_access(self) -> None:
        runner = FakeRunner(binaries={"caligula": "/opt/homebrew/bin/caligula"}, capture_responses={})
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=runner,
            fs=FakeFileSystem(files={Path("/tmp/debian.iso")}),
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(
            argv=(
                "--iso", "/tmp/debian.iso",
                "--volume", "/Volumes/SANDISK USB",
                "--name", "odva-13",
                "--sha256", "not-a-sha",
            ),
            deps=deps,
            stdout=stdout,
            stderr=stderr,
            stdin_is_tty=False,
        )
        self.assertEqual(code, EXIT_USAGE)
        self.assertIn(ERR_SHA256_INVALID, stderr.getvalue())
        self.assertEqual(runner.capture_calls, [])

    def test_refuses_internal_disk_on_macos(self) -> None:
        iso = Path("/tmp/debian.iso")
        runner = FakeRunner(
            binaries={"caligula": "/opt/homebrew/bin/caligula"},
            capture_responses=_darwin_internal_responses(volume="/"),
        )
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=runner,
            fs=FakeFileSystem(files={iso}),
            prompt=FakePrompt(answer="yes"),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(
            argv=("--iso", str(iso), "--volume", "/", "--name", "bad", "--yes", "--json"),
            deps=deps,
            stdout=stdout,
            stderr=stderr,
            stdin_is_tty=False,
        )
        self.assertEqual(code, EXIT_FAILURE)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["code"], ERR_INTERNAL_DISK_REFUSED)
        self.assertEqual(runner.interactive_calls, [])

    def test_dry_run_resolves_removable_usb_and_writes_nothing(self) -> None:
        iso = Path("/tmp/debian.iso")
        runner = FakeRunner(
            binaries={"caligula": "/opt/homebrew/bin/caligula"},
            capture_responses=_darwin_usb_responses(),
        )
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=runner,
            fs=FakeFileSystem(files={iso}, sha_map={iso: _VALID_SHA}),
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(
            argv=(
                "--iso", str(iso),
                "--volume", "/Volumes/SANDISK USB",
                "--name", "odva-verify-13",
                "--sha256", _VALID_SHA,
                "--dry-run",
                "--json",
            ),
            deps=deps,
            stdout=stdout,
            stderr=stderr,
            stdin_is_tty=False,
        )
        self.assertEqual(code, EXIT_OK)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["status"], REPORT_STATUS_DRY_RUN)
        self.assertEqual(payload["targetDevice"], "/dev/disk4")
        self.assertEqual(payload["labelStatus"], LABEL_STATUS_PLANNED)
        self.assertFalse(payload["ejected"])
        self.assertEqual(runner.interactive_calls, [])

    def test_sha256_mismatch_refuses_before_unmount(self) -> None:
        iso = Path("/tmp/debian.iso")
        runner = FakeRunner(
            binaries={"caligula": "/opt/homebrew/bin/caligula"},
            capture_responses=_darwin_usb_responses(),
        )
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=runner,
            fs=FakeFileSystem(files={iso}, sha_map={iso: _OTHER_SHA}),
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(
            argv=(
                "--iso", str(iso),
                "--volume", "/Volumes/SANDISK USB",
                "--name", "odva-13",
                "--sha256", _VALID_SHA,
                "--yes",
            ),
            deps=deps,
            stdout=stdout,
            stderr=stderr,
            stdin_is_tty=False,
        )
        self.assertEqual(code, EXIT_FAILURE)
        self.assertIn(ERR_SHA256_MISMATCH, stderr.getvalue())
        self.assertEqual(runner.capture_calls, [])

    def test_requires_yes_when_stdin_is_not_tty(self) -> None:
        iso = Path("/tmp/debian.iso")
        runner = FakeRunner(
            binaries={"caligula": "/opt/homebrew/bin/caligula"},
            capture_responses=_darwin_usb_responses(),
        )
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=runner,
            fs=FakeFileSystem(files={iso}),
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(
            argv=("--iso", str(iso), "--volume", "/Volumes/SANDISK USB", "--name", "odva-13"),
            deps=deps,
            stdout=stdout,
            stderr=stderr,
            stdin_is_tty=False,
        )
        self.assertEqual(code, EXIT_USAGE)
        self.assertIn(ERR_CONFIRMATION_REQUIRED, stderr.getvalue())

    def test_declined_confirmation_exits_cancelled(self) -> None:
        iso = Path("/tmp/debian.iso")
        runner = FakeRunner(
            binaries={"caligula": "/opt/homebrew/bin/caligula"},
            capture_responses=_darwin_usb_responses(),
        )
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=runner,
            fs=FakeFileSystem(files={iso}),
            prompt=FakePrompt(answer="n"),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(
            argv=("--iso", str(iso), "--volume", "/Volumes/SANDISK USB", "--name", "odva-13"),
            deps=deps,
            stdout=stdout,
            stderr=stderr,
            stdin_is_tty=True,
        )
        self.assertEqual(code, EXIT_CANCELLED)
        self.assertIn(ERR_CONFIRMATION_DECLINED, stderr.getvalue())

    def test_full_burn_with_eject_and_readonly_iso_note(self) -> None:
        iso = Path("/tmp/debian.iso")
        runner = FakeRunner(
            binaries={"caligula": "/opt/homebrew/bin/caligula"},
            capture_responses=_darwin_usb_responses(),
            interactive_exit=0,
        )
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=runner,
            fs=FakeFileSystem(files={iso}, sha_map={iso: _VALID_SHA}),
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(
            argv=(
                "--iso", str(iso),
                "--volume", "/Volumes/SANDISK USB",
                "--name", "odva-verify-13",
                "--sha256", _VALID_SHA,
                "--yes",
                "--json",
            ),
            deps=deps,
            stdout=stdout,
            stderr=stderr,
            stdin_is_tty=False,
        )
        self.assertEqual(code, EXIT_OK)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["status"], REPORT_STATUS_BURNED)
        self.assertEqual(payload["labelStatus"], LABEL_STATUS_READONLY_ISO9660)
        self.assertTrue(payload["ejected"])
        self.assertEqual(
            runner.interactive_calls,
            [
                (
                    "caligula",
                    "burn",
                    "--force",
                    "--compression",
                    "auto",
                    "--root",
                    "always",
                    "--hash",
                    _VALID_SHA,
                    "-o",
                    "/dev/disk4",
                    str(iso),
                )
            ],
        )

    def test_seed_remasters_iso_with_xorriso_and_cleans_up_temp_file(self) -> None:
        iso = Path("/tmp/debian.iso")
        seed = Path("/tmp/seed-dir")
        temp_iso = Path("/tmp/odva-burn-seed.iso")
        responses = _darwin_usb_responses()
        xorriso_argv = (
            "xorriso",
            "-indev", str(iso),
            "-outdev", str(temp_iso),
            "-volid", "odva-verify-13",
            "-map", str(seed), "/",
            "-boot_image", "any", "replay",
        )
        responses[xorriso_argv] = CommandResult(exit_code=0, stdout="", stderr="")
        runner = FakeRunner(
            binaries={"caligula": "/opt/homebrew/bin/caligula", "xorriso": "/opt/homebrew/bin/xorriso"},
            capture_responses=responses,
            interactive_exit=0,
        )
        fs = FakeFileSystem(files={iso}, dirs={seed}, temp_iso=temp_iso)
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=runner,
            fs=fs,
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(
            argv=(
                "--iso", str(iso),
                "--volume", "/Volumes/SANDISK USB",
                "--name", "odva-verify-13",
                "--seed", str(seed),
                "--no-eject",
                "--yes",
                "--json",
            ),
            deps=deps,
            stdout=stdout,
            stderr=stderr,
            stdin_is_tty=False,
        )
        self.assertEqual(code, EXIT_OK)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["labelStatus"], LABEL_STATUS_STAMPED_IN_ISO)
        self.assertFalse(payload["ejected"])
        self.assertEqual(fs.removed_paths, [temp_iso])
        self.assertEqual(
            runner.interactive_calls,
            [
                (
                    "caligula",
                    "burn",
                    "--force",
                    "--compression",
                    "auto",
                    "--root",
                    "always",
                    "--hash",
                    "skip",
                    "-o",
                    "/dev/disk4",
                    str(temp_iso),
                )
            ],
        )

    def test_partial_failure_reports_completed_steps(self) -> None:
        iso = Path("/tmp/debian.iso")
        runner = FakeRunner(
            binaries={"caligula": "/opt/homebrew/bin/caligula"},
            capture_responses=_darwin_usb_responses(),
            interactive_exit=1,
        )
        deps = BurnDependencies(
            platform=PLATFORM_DARWIN,
            runner=runner,
            fs=FakeFileSystem(files={iso}),
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run_cli(
            argv=(
                "--iso", str(iso),
                "--volume", "/Volumes/SANDISK USB",
                "--name", "odva-13",
                "--yes",
                "--json",
            ),
            deps=deps,
            stdout=stdout,
            stderr=stderr,
            stdin_is_tty=False,
        )
        self.assertEqual(code, EXIT_FAILURE)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["code"], ERR_INTERRUPTED)
        self.assertIn("unmount-disk", payload["details"]["completedSteps"])
        self.assertEqual(payload["details"]["failedStep"], "caligula-burn")

    def test_linux_removable_usb_resolution_and_missing_tool_and_missing_iso(self) -> None:
        iso = Path("/tmp/debian.iso")
        responses = {
            ("findmnt", "-n", "-o", "SOURCE", "--target", "/media/usb"): CommandResult(
                exit_code=0, stdout="/dev/sdb1\n", stderr=""
            ),
            ("lsblk", "-J", "-b", "-n", "-o", "NAME,PKNAME,RM,TRAN,SIZE,MODEL", "/dev/sdb1"): CommandResult(
                exit_code=0,
                stdout=json.dumps({"blockdevices": [{"name": "sdb1", "pkname": "sdb", "rm": True, "tran": "usb"}]}),
                stderr="",
            ),
            ("lsblk", "-J", "-b", "-d", "-o", "NAME,RM,TRAN,SIZE,MODEL", "/dev/sdb"): CommandResult(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "blockdevices": [
                            {"name": "sdb", "rm": True, "tran": "usb", "size": 64_000_000_000, "model": "SanDisk"}
                        ]
                    }
                ),
                stderr="",
            ),
        }
        # Missing caligula
        deps_no_tool = BurnDependencies(
            platform=PLATFORM_LINUX,
            runner=FakeRunner(binaries={}, capture_responses=responses),
            fs=FakeFileSystem(files={iso}),
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        out1, err1 = io.StringIO(), io.StringIO()
        code1 = run_cli(
            argv=("--iso", str(iso), "--volume", "/media/usb", "--name", "odva-13", "--dry-run"),
            deps=deps_no_tool,
            stdout=out1,
            stderr=err1,
            stdin_is_tty=False,
        )
        self.assertEqual(code1, EXIT_FAILURE)
        self.assertIn(ERR_TOOL_MISSING, err1.getvalue())

        # Missing ISO
        deps_no_iso = BurnDependencies(
            platform=PLATFORM_LINUX,
            runner=FakeRunner(binaries={"caligula": "/usr/bin/caligula"}, capture_responses=responses),
            fs=FakeFileSystem(files=set()),
            prompt=FakePrompt(answer=None),
            logger=_test_logger(),
        )
        out2, err2 = io.StringIO(), io.StringIO()
        code2 = run_cli(
            argv=("--iso", str(iso), "--volume", "/media/usb", "--name", "odva-13", "--dry-run"),
            deps=deps_no_iso,
            stdout=out2,
            stderr=err2,
            stdin_is_tty=False,
        )
        self.assertEqual(code2, EXIT_FAILURE)
        self.assertIn(ERR_ISO_NOT_FOUND, err2.getvalue())


if __name__ == "__main__":
    unittest.main()
