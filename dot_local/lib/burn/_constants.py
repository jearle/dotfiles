"""Constants for the burn CLI."""

from __future__ import annotations

from typing import Final

COMMAND_NAME: Final[str] = "burn"

# Option names (single source of truth for parsing and help text)
OPT_ISO: Final[str] = "--iso"
OPT_VOLUME: Final[str] = "--volume"
OPT_NAME: Final[str] = "--name"
OPT_SHA256: Final[str] = "--sha256"
OPT_SEED: Final[str] = "--seed"
OPT_EJECT: Final[str] = "--eject"
OPT_NO_EJECT: Final[str] = "--no-eject"
OPT_DRY_RUN: Final[str] = "--dry-run"
OPT_YES: Final[str] = "--yes"
OPT_JSON: Final[str] = "--json"
OPT_HELP: Final[str] = "--help"
OPT_HELP_SHORT: Final[str] = "-h"

# Defaults
DEFAULT_EJECT: Final[bool] = True
DEFAULT_DRY_RUN: Final[bool] = False
DEFAULT_YES: Final[bool] = False
DEFAULT_JSON: Final[bool] = False

# Exit codes
EXIT_OK: Final[int] = 0
EXIT_FAILURE: Final[int] = 1
EXIT_USAGE: Final[int] = 2
EXIT_CANCELLED: Final[int] = 130

# Validation constants
SHA256_HEX_LENGTH: Final[int] = 64
SHA256_CHUNK_BYTES: Final[int] = 1024 * 1024
MAX_VOLUME_NAME_LENGTH: Final[int] = 32

# Platform identifiers
PLATFORM_DARWIN: Final[str] = "darwin"
PLATFORM_LINUX: Final[str] = "linux"

# Tool binary names
BIN_CALIGULA: Final[str] = "caligula"
BIN_XORRISO: Final[str] = "xorriso"
BIN_DISKUTIL: Final[str] = "diskutil"
BIN_FINDMNT: Final[str] = "findmnt"
BIN_LSBLK: Final[str] = "lsblk"
BIN_UMOUNT: Final[str] = "umount"
BIN_EJECT: Final[str] = "eject"

# Label outcome statuses
LABEL_STATUS_STAMPED_IN_ISO: Final[str] = "stamped-in-iso"
LABEL_STATUS_RELABELED_PARTITION: Final[str] = "relabeled-partition"
LABEL_STATUS_READONLY_ISO9660: Final[str] = "readonly-iso9660"
LABEL_STATUS_PLANNED: Final[str] = "planned"

# Report statuses
REPORT_STATUS_BURNED: Final[str] = "burned"
REPORT_STATUS_DRY_RUN: Final[str] = "dry-run"

# Stable error codes
ERR_USAGE: Final[str] = "BURN_USAGE_ERROR"
ERR_ISO_NOT_FOUND: Final[str] = "BURN_ISO_NOT_FOUND"
ERR_SEED_NOT_FOUND: Final[str] = "BURN_SEED_NOT_FOUND"
ERR_SHA256_INVALID: Final[str] = "BURN_SHA256_INVALID"
ERR_SHA256_MISMATCH: Final[str] = "BURN_SHA256_MISMATCH"
ERR_UNSUPPORTED_PLATFORM: Final[str] = "BURN_UNSUPPORTED_PLATFORM"
ERR_VOLUME_NOT_FOUND: Final[str] = "BURN_VOLUME_NOT_FOUND"
ERR_INTERNAL_DISK_REFUSED: Final[str] = "BURN_INTERNAL_DISK_REFUSED"
ERR_CONFIRMATION_REQUIRED: Final[str] = "BURN_CONFIRMATION_REQUIRED"
ERR_CONFIRMATION_DECLINED: Final[str] = "BURN_CONFIRMATION_DECLINED"
ERR_TOOL_MISSING: Final[str] = "BURN_TOOL_MISSING"
ERR_COMMAND_FAILED: Final[str] = "BURN_COMMAND_FAILED"
ERR_INTERRUPTED: Final[str] = "BURN_INTERRUPTED"

__all__ = (
    "BIN_CALIGULA",
    "BIN_DISKUTIL",
    "BIN_EJECT",
    "BIN_FINDMNT",
    "BIN_LSBLK",
    "BIN_UMOUNT",
    "BIN_XORRISO",
    "COMMAND_NAME",
    "DEFAULT_DRY_RUN",
    "DEFAULT_EJECT",
    "DEFAULT_JSON",
    "DEFAULT_YES",
    "ERR_COMMAND_FAILED",
    "ERR_CONFIRMATION_DECLINED",
    "ERR_CONFIRMATION_REQUIRED",
    "ERR_INTERNAL_DISK_REFUSED",
    "ERR_INTERRUPTED",
    "ERR_ISO_NOT_FOUND",
    "ERR_SEED_NOT_FOUND",
    "ERR_SHA256_INVALID",
    "ERR_SHA256_MISMATCH",
    "ERR_TOOL_MISSING",
    "ERR_UNSUPPORTED_PLATFORM",
    "ERR_USAGE",
    "ERR_VOLUME_NOT_FOUND",
    "EXIT_CANCELLED",
    "EXIT_FAILURE",
    "EXIT_OK",
    "EXIT_USAGE",
    "LABEL_STATUS_PLANNED",
    "LABEL_STATUS_READONLY_ISO9660",
    "LABEL_STATUS_RELABELED_PARTITION",
    "LABEL_STATUS_STAMPED_IN_ISO",
    "MAX_VOLUME_NAME_LENGTH",
    "OPT_DRY_RUN",
    "OPT_EJECT",
    "OPT_HELP",
    "OPT_HELP_SHORT",
    "OPT_ISO",
    "OPT_JSON",
    "OPT_NAME",
    "OPT_NO_EJECT",
    "OPT_SEED",
    "OPT_SHA256",
    "OPT_VOLUME",
    "OPT_YES",
    "PLATFORM_DARWIN",
    "PLATFORM_LINUX",
    "REPORT_STATUS_BURNED",
    "REPORT_STATUS_DRY_RUN",
    "SHA256_CHUNK_BYTES",
    "SHA256_HEX_LENGTH",
)
