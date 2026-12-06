"""Immutable domain records and dependency protocols for the burn CLI."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from logger._logger import Logger


@dataclass(frozen=True, slots=True, kw_only=True)
class BurnConfig:
    iso_path: Path
    volume_path: str
    volume_name: str
    sha256: str | None
    seed_dir: Path | None
    eject: bool
    dry_run: bool
    yes: bool
    json_output: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class HelpRequested:
    json_output: bool
    help_text: str


@dataclass(frozen=True, slots=True, kw_only=True)
class TargetDevice:
    volume_path: str
    whole_disk: str
    raw_disk: str
    model: str
    size_bytes: int | None
    protocol: str
    is_internal: bool
    is_removable: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class BurnPlan:
    iso_path: Path
    iso_sha256: str | None
    target: TargetDevice
    volume_name: str
    seed_dir: Path | None
    eject: bool
    caligula_argv: tuple[str, ...]
    planned_steps: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class BurnReport:
    status: str
    iso_path: str
    iso_sha256: str | None
    target_device: str
    target_model: str
    volume_name: str
    label_status: str
    label_note: str | None
    ejected: bool
    steps: tuple[str, ...]
    caligula_argv: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class CommandResult:
    exit_code: int
    stdout: str
    stderr: str


class ProcessRunner(Protocol):
    def which(self, *, binary: str) -> str | None: ...

    def run_capture(self, *, argv: tuple[str, ...]) -> CommandResult: ...

    def run_interactive(self, *, argv: tuple[str, ...]) -> int: ...


class FileSystemPort(Protocol):
    def is_file(self, *, path: Path) -> bool: ...

    def is_dir(self, *, path: Path) -> bool: ...

    def compute_sha256(self, *, path: Path) -> str: ...

    def make_temp_iso_path(self) -> Path: ...

    def remove_file_if_exists(self, *, path: Path) -> None: ...


class PromptPort(Protocol):
    def read_confirmation(self, *, message: str) -> str | None: ...


@dataclass(frozen=True, slots=True, kw_only=True)
class BurnDependencies:
    platform: str
    runner: ProcessRunner
    fs: FileSystemPort
    prompt: PromptPort
    logger: Logger


__all__ = (
    "BurnConfig",
    "BurnDependencies",
    "BurnPlan",
    "BurnReport",
    "CommandResult",
    "FileSystemPort",
    "HelpRequested",
    "ProcessRunner",
    "PromptPort",
    "TargetDevice",
)
