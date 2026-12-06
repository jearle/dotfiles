"""Typed error variants for the burn CLI."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True, kw_only=True)
class UsageError:
    message: str


@dataclass(frozen=True, slots=True, kw_only=True)
class IsoNotFound:
    path: str


@dataclass(frozen=True, slots=True, kw_only=True)
class SeedNotFound:
    path: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Sha256Invalid:
    provided: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Sha256Mismatch:
    path: str
    expected: str
    actual: str


@dataclass(frozen=True, slots=True, kw_only=True)
class UnsupportedPlatform:
    platform: str


@dataclass(frozen=True, slots=True, kw_only=True)
class VolumeNotFound:
    volume: str
    detail: str


@dataclass(frozen=True, slots=True, kw_only=True)
class InternalDiskRefused:
    volume: str
    device: str
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ConfirmationRequired:
    device: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ConfirmationDeclined:
    device: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ToolMissing:
    tool: str
    install_hint: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CommandFailed:
    step: str
    argv: tuple[str, ...]
    exit_code: int
    stderr: str


@dataclass(frozen=True, slots=True, kw_only=True)
class BurnInterrupted:
    completed_steps: tuple[str, ...]
    cause: CommandFailed


type BurnError = (
    UsageError
    | IsoNotFound
    | SeedNotFound
    | Sha256Invalid
    | Sha256Mismatch
    | UnsupportedPlatform
    | VolumeNotFound
    | InternalDiskRefused
    | ConfirmationRequired
    | ConfirmationDeclined
    | ToolMissing
    | CommandFailed
    | BurnInterrupted
)

__all__ = (
    "BurnError",
    "BurnInterrupted",
    "CommandFailed",
    "ConfirmationDeclined",
    "ConfirmationRequired",
    "InternalDiskRefused",
    "IsoNotFound",
    "SeedNotFound",
    "Sha256Invalid",
    "Sha256Mismatch",
    "ToolMissing",
    "UnsupportedPlatform",
    "UsageError",
    "VolumeNotFound",
)
