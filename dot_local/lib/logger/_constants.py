"""Constants for the Pino-style dotfiles logger."""

from __future__ import annotations

from typing import Final

# Pino numeric log levels
LEVEL_TRACE: Final[int] = 10
LEVEL_DEBUG: Final[int] = 20
LEVEL_INFO: Final[int] = 30
LEVEL_WARN: Final[int] = 40
LEVEL_ERROR: Final[int] = 50
LEVEL_FATAL: Final[int] = 60

LEVEL_NAME_TO_NUMBER: Final[dict[str, int]] = {
    "trace": LEVEL_TRACE,
    "debug": LEVEL_DEBUG,
    "info": LEVEL_INFO,
    "warn": LEVEL_WARN,
    "warning": LEVEL_WARN,
    "error": LEVEL_ERROR,
    "fatal": LEVEL_FATAL,
}

LEVEL_NUMBER_TO_LABEL: Final[dict[int, str]] = {
    LEVEL_TRACE: "TRACE",
    LEVEL_DEBUG: "DEBUG",
    LEVEL_INFO: "INFO",
    LEVEL_WARN: "WARN",
    LEVEL_ERROR: "ERROR",
    LEVEL_FATAL: "FATAL",
}

DEFAULT_LOG_LEVEL: Final[str] = "info"
LOG_FORMAT_JSON: Final[str] = "json"
LOG_FORMAT_PRETTY: Final[str] = "pretty"

ENV_LOG_LEVEL: Final[str] = "LOG_LEVEL"
ENV_LOG_FORMAT: Final[str] = "LOG_FORMAT"

LOG_REDACT_CENSOR: Final[str] = "[REDACTED]"
LOG_REDACT_KEYS: Final[frozenset[str]] = frozenset(
    (
        "authorization",
        "cookie",
        "set-cookie",
        "token",
        "access_token",
        "refresh_token",
        "password",
        "secret",
        "private_key",
        "api_key",
    )
)

__all__ = (
    "DEFAULT_LOG_LEVEL",
    "ENV_LOG_FORMAT",
    "ENV_LOG_LEVEL",
    "LEVEL_DEBUG",
    "LEVEL_ERROR",
    "LEVEL_FATAL",
    "LEVEL_INFO",
    "LEVEL_NAME_TO_NUMBER",
    "LEVEL_NUMBER_TO_LABEL",
    "LEVEL_TRACE",
    "LEVEL_WARN",
    "LOG_FORMAT_JSON",
    "LOG_FORMAT_PRETTY",
    "LOG_REDACT_CENSOR",
    "LOG_REDACT_KEYS",
)
