"""Concrete OS adapters for subprocess, filesystem, and terminal prompts."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TextIO

from logger._logger import create_logger

from ._constants import COMMAND_NAME, SHA256_CHUNK_BYTES
from ._types import BurnDependencies, CommandResult


class SubprocessRunner:
    def which(self, *, binary: str) -> str | None:
        return shutil.which(binary)

    def run_capture(self, *, argv: tuple[str, ...]) -> CommandResult:
        try:
            completed = subprocess.run(
                list(argv),
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError as error:
            return CommandResult(exit_code=127, stdout="", stderr=str(error))
        return CommandResult(
            exit_code=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )

    def run_interactive(self, *, argv: tuple[str, ...]) -> int:
        try:
            completed = subprocess.run(list(argv), check=False)
        except FileNotFoundError:
            return 127
        return completed.returncode


class LocalFileSystem:
    def is_file(self, *, path: Path) -> bool:
        return path.is_file()

    def is_dir(self, *, path: Path) -> bool:
        return path.is_dir()

    def compute_sha256(self, *, path: Path) -> str:
        hasher = hashlib.sha256()
        with path.open("rb") as handle:
            while True:
                chunk = handle.read(SHA256_CHUNK_BYTES)
                if not chunk:
                    break
                hasher.update(chunk)
        return hasher.hexdigest()

    def make_temp_iso_path(self) -> Path:
        handle = tempfile.NamedTemporaryFile(prefix="odva-burn-", suffix=".iso", delete=False)
        temp_path = Path(handle.name)
        handle.close()
        temp_path.unlink(missing_ok=True)
        return temp_path

    def remove_file_if_exists(self, *, path: Path) -> None:
        path.unlink(missing_ok=True)


class TerminalPrompt:
    def __init__(self, *, stdin: TextIO, stderr: TextIO) -> None:
        self._stdin = stdin
        self._stderr = stderr

    def read_confirmation(self, *, message: str) -> str | None:
        self._stderr.write(message)
        self._stderr.flush()
        line = self._stdin.readline()
        if line == "":
            return None
        return line


def create_default_dependencies(
    *,
    stdin: TextIO | None = None,
    stderr: TextIO | None = None,
) -> BurnDependencies:
    """Build real host dependencies at the CLI entrypoint."""
    in_stream = stdin if stdin is not None else sys.stdin
    err_stream = stderr if stderr is not None else sys.stderr
    logger = create_logger(name=COMMAND_NAME, stream=err_stream)
    return BurnDependencies(
        platform=sys.platform,
        runner=SubprocessRunner(),
        fs=LocalFileSystem(),
        prompt=TerminalPrompt(stdin=in_stream, stderr=err_stream),
        logger=logger,
    )


__all__ = (
    "LocalFileSystem",
    "SubprocessRunner",
    "TerminalPrompt",
    "create_default_dependencies",
)
