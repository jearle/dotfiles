"""Pino-style structured logger for dotfiles CLIs."""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Callable, Mapping, Protocol, TextIO

from ._constants import (
    DEFAULT_LOG_LEVEL,
    ENV_LOG_FORMAT,
    ENV_LOG_LEVEL,
    LEVEL_DEBUG,
    LEVEL_ERROR,
    LEVEL_FATAL,
    LEVEL_INFO,
    LEVEL_NAME_TO_NUMBER,
    LEVEL_NUMBER_TO_LABEL,
    LEVEL_TRACE,
    LEVEL_WARN,
    LOG_FORMAT_JSON,
    LOG_FORMAT_PRETTY,
    LOG_REDACT_CENSOR,
    LOG_REDACT_KEYS,
)


class Logger(Protocol):
    def trace(self, msg: str, **fields: Any) -> None: ...

    def debug(self, msg: str, **fields: Any) -> None: ...

    def info(self, msg: str, **fields: Any) -> None: ...

    def warn(self, msg: str, **fields: Any) -> None: ...

    def error(self, msg: str, **fields: Any) -> None: ...

    def fatal(self, msg: str, **fields: Any) -> None: ...

    def child(self, **bindings: Any) -> Logger: ...


def _redact_value(*, key: str, value: Any) -> Any:
    is_sensitive_key = key.lower() in LOG_REDACT_KEYS
    if is_sensitive_key:
        return LOG_REDACT_CENSOR
    if isinstance(value, Mapping):
        return {str(k): _redact_value(key=str(k), value=v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_value(key="", value=item) for item in value]
    return value


def _resolve_level(*, level: str) -> int:
    normalized = level.strip().lower()
    return LEVEL_NAME_TO_NUMBER.get(normalized, LEVEL_INFO)


def _format_pretty_fields(*, fields: dict[str, Any]) -> str:
    parts: list[str] = []
    for key, value in fields.items():
        if value is None:
            continue
        rendered = json.dumps(value, default=str) if isinstance(value, (dict, list)) else str(value)
        parts.append(f"{key}={rendered}")
    return " ".join(parts)


class PinoLogger:
    def __init__(
        self,
        *,
        name: str,
        min_level: int,
        stream: TextIO,
        fmt: str,
        bindings: dict[str, Any],
        now_ms: Callable[[], int],
    ) -> None:
        self._name = name
        self._min_level = min_level
        self._stream = stream
        self._fmt = fmt
        self._bindings = dict(bindings)
        self._now_ms = now_ms

    def _emit(self, *, level: int, msg: str, fields: dict[str, Any]) -> None:
        below_threshold = level < self._min_level
        if below_threshold:
            return

        epoch_ms = self._now_ms()
        merged: dict[str, Any] = {}
        for key, value in self._bindings.items():
            merged[key] = _redact_value(key=key, value=value)
        for key, value in fields.items():
            merged[key] = _redact_value(key=key, value=value)

        if self._fmt == LOG_FORMAT_JSON:
            record: dict[str, Any] = {
                "level": level,
                "time": epoch_ms,
                "name": self._name,
                "msg": msg,
            }
            for key, value in merged.items():
                if value is not None:
                    record[key] = value
            line = json.dumps(record, default=str, separators=(",", ":"))
            self._stream.write(f"{line}\n")
            return

        dt = datetime.fromtimestamp(epoch_ms / 1000.0, tz=timezone.utc).astimezone()
        ts = dt.strftime("%H:%M:%S")
        label = LEVEL_NUMBER_TO_LABEL.get(level, str(level))
        extra = _format_pretty_fields(fields=merged)
        suffix = f" {extra}" if extra else ""
        self._stream.write(f"[{ts}] {label} ({self._name}): {msg}{suffix}\n")

    def trace(self, msg: str, **fields: Any) -> None:
        self._emit(level=LEVEL_TRACE, msg=msg, fields=fields)

    def debug(self, msg: str, **fields: Any) -> None:
        self._emit(level=LEVEL_DEBUG, msg=msg, fields=fields)

    def info(self, msg: str, **fields: Any) -> None:
        self._emit(level=LEVEL_INFO, msg=msg, fields=fields)

    def warn(self, msg: str, **fields: Any) -> None:
        self._emit(level=LEVEL_WARN, msg=msg, fields=fields)

    def error(self, msg: str, **fields: Any) -> None:
        self._emit(level=LEVEL_ERROR, msg=msg, fields=fields)

    def fatal(self, msg: str, **fields: Any) -> None:
        self._emit(level=LEVEL_FATAL, msg=msg, fields=fields)

    def child(self, **bindings: Any) -> PinoLogger:
        combined = dict(self._bindings)
        combined.update(bindings)
        return PinoLogger(
            name=self._name,
            min_level=self._min_level,
            stream=self._stream,
            fmt=self._fmt,
            bindings=combined,
            now_ms=self._now_ms,
        )


def create_logger(
    *,
    name: str,
    level: str | None = None,
    stream: TextIO | None = None,
    fmt: str | None = None,
    env: Mapping[str, str] | None = None,
    now_ms: Callable[[], int] | None = None,
) -> PinoLogger:
    """Create a Pino-style logger writing to stream (stderr by default)."""
    env_map = env if env is not None else os.environ
    target_stream = stream if stream is not None else sys.stderr
    resolved_level_name = level if level is not None else env_map.get(ENV_LOG_LEVEL, DEFAULT_LOG_LEVEL)
    min_level = _resolve_level(level=resolved_level_name)

    if fmt is not None:
        resolved_fmt = fmt.strip().lower()
    else:
        env_fmt = env_map.get(ENV_LOG_FORMAT)
        if env_fmt is not None and len(env_fmt.strip()) > 0:
            resolved_fmt = env_fmt.strip().lower()
        else:
            is_tty = hasattr(target_stream, "isatty") and target_stream.isatty()
            resolved_fmt = LOG_FORMAT_PRETTY if is_tty else LOG_FORMAT_JSON

    clock = now_ms if now_ms is not None else (lambda: int(time.time() * 1000))
    return PinoLogger(
        name=name,
        min_level=min_level,
        stream=target_stream,
        fmt=resolved_fmt,
        bindings={},
        now_ms=clock,
    )


__all__ = ("Logger", "PinoLogger", "create_logger")
