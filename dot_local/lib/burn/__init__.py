"""Public API for the caligula-driven burn CLI."""

from __future__ import annotations

from ._adapters import create_default_dependencies
from ._cli import run_cli
from ._constants import EXIT_CANCELLED, EXIT_FAILURE, EXIT_OK, EXIT_USAGE
from ._parse import format_help, parse_args

__all__ = (
    "EXIT_CANCELLED",
    "EXIT_FAILURE",
    "EXIT_OK",
    "EXIT_USAGE",
    "create_default_dependencies",
    "format_help",
    "parse_args",
    "run_cli",
)
