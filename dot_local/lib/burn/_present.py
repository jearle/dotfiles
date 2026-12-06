"""Single presentation boundary mapping outcomes to streams and exit codes."""

from __future__ import annotations

import json
from typing import Any, TextIO, assert_never

from ._constants import (
    ERR_COMMAND_FAILED,
    ERR_CONFIRMATION_DECLINED,
    ERR_CONFIRMATION_REQUIRED,
    ERR_INTERNAL_DISK_REFUSED,
    ERR_INTERRUPTED,
    ERR_ISO_NOT_FOUND,
    ERR_SEED_NOT_FOUND,
    ERR_SHA256_INVALID,
    ERR_SHA256_MISMATCH,
    ERR_TOOL_MISSING,
    ERR_UNSUPPORTED_PLATFORM,
    ERR_USAGE,
    ERR_VOLUME_NOT_FOUND,
    EXIT_CANCELLED,
    EXIT_FAILURE,
    EXIT_OK,
    EXIT_USAGE,
    OPT_YES,
)
from ._errors import (
    BurnError,
    BurnInterrupted,
    CommandFailed,
    ConfirmationDeclined,
    ConfirmationRequired,
    InternalDiskRefused,
    IsoNotFound,
    SeedNotFound,
    Sha256Invalid,
    Sha256Mismatch,
    ToolMissing,
    UnsupportedPlatform,
    UsageError,
    VolumeNotFound,
)
from ._types import BurnReport, HelpRequested


def _error_details(*, error: BurnError) -> tuple[str, str, int, dict[str, Any]]:
    match error:
        case UsageError(message=message):
            return (ERR_USAGE, message, EXIT_USAGE, {})
        case IsoNotFound(path=path):
            return (ERR_ISO_NOT_FOUND, f"ISO file not found: {path}", EXIT_FAILURE, {"path": path})
        case SeedNotFound(path=path):
            return (ERR_SEED_NOT_FOUND, f"seed directory not found: {path}", EXIT_FAILURE, {"path": path})
        case Sha256Invalid(provided=provided):
            msg = f"invalid --sha256 digest (expected 64 hex chars): {provided}"
            return (ERR_SHA256_INVALID, msg, EXIT_USAGE, {"provided": provided})
        case Sha256Mismatch(path=path, expected=expected, actual=actual):
            msg = f"SHA-256 mismatch for {path}: expected {expected}, got {actual}"
            extra = {"path": path, "expected": expected, "actual": actual}
            return (ERR_SHA256_MISMATCH, msg, EXIT_FAILURE, extra)
        case UnsupportedPlatform(platform=platform):
            msg = f"unsupported platform: {platform} (supported: darwin, linux)"
            return (ERR_UNSUPPORTED_PLATFORM, msg, EXIT_FAILURE, {"platform": platform})
        case VolumeNotFound(volume=volume, detail=detail):
            msg = f"unable to resolve volume {volume}: {detail}"
            return (ERR_VOLUME_NOT_FOUND, msg, EXIT_FAILURE, {"volume": volume, "detail": detail})
        case InternalDiskRefused(volume=volume, device=device, reason=reason):
            msg = f"refused non-removable disk {device} for {volume}: {reason}"
            extra = {"volume": volume, "device": device, "reason": reason}
            return (ERR_INTERNAL_DISK_REFUSED, msg, EXIT_FAILURE, extra)
        case ConfirmationRequired(device=device):
            msg = f"stdin is not a terminal; pass {OPT_YES} to confirm erasing {device}"
            return (ERR_CONFIRMATION_REQUIRED, msg, EXIT_USAGE, {"device": device})
        case ConfirmationDeclined(device=device):
            msg = f"aborted: confirmation declined for {device}"
            return (ERR_CONFIRMATION_DECLINED, msg, EXIT_CANCELLED, {"device": device})
        case ToolMissing(tool=tool, install_hint=install_hint):
            msg = f"required tool missing: {tool} ({install_hint})"
            return (ERR_TOOL_MISSING, msg, EXIT_FAILURE, {"tool": tool, "installHint": install_hint})
        case CommandFailed(step=step, argv=argv, exit_code=exit_code, stderr=stderr):
            msg = f"step {step} failed (exit {exit_code}): {stderr or 'no stderr'}"
            extra = {"step": step, "argv": list(argv), "commandExitCode": exit_code, "stderr": stderr}
            return (ERR_COMMAND_FAILED, msg, EXIT_FAILURE, extra)
        case BurnInterrupted(completed_steps=completed_steps, cause=cause):
            done = ", ".join(completed_steps) if completed_steps else "none"
            msg = (
                f"burn stopped at {cause.step} (exit {cause.exit_code}); "
                f"completed: {done}; detail: {cause.stderr or 'no stderr'}"
            )
            extra = {
                "completedSteps": list(completed_steps),
                "failedStep": cause.step,
                "argv": list(cause.argv),
                "commandExitCode": cause.exit_code,
                "stderr": cause.stderr,
            }
            return (ERR_INTERRUPTED, msg, EXIT_FAILURE, extra)
        case _:
            assert_never(error)


def _write_json(*, stream: TextIO, payload: dict[str, Any]) -> None:
    encoded = json.dumps(payload, sort_keys=True)
    stream.write(f"{encoded}\n")


def present_help(*, help_req: HelpRequested, stdout: TextIO) -> int:
    """Render help in text or JSON mode and return EXIT_OK."""
    if help_req.json_output:
        _write_json(stream=stdout, payload={"status": "help", "help": help_req.help_text})
        return EXIT_OK
    stdout.write(help_req.help_text)
    return EXIT_OK


def present_report(*, report: BurnReport, json_output: bool, stdout: TextIO) -> int:
    """Render a successful dry-run or burn report and return EXIT_OK."""
    if json_output:
        payload = {
            "status": report.status,
            "isoPath": report.iso_path,
            "isoSha256": report.iso_sha256,
            "targetDevice": report.target_device,
            "targetModel": report.target_model,
            "volumeName": report.volume_name,
            "labelStatus": report.label_status,
            "labelNote": report.label_note,
            "ejected": report.ejected,
            "steps": list(report.steps),
            "caligulaArgv": list(report.caligula_argv),
        }
        _write_json(stream=stdout, payload=payload)
        return EXIT_OK

    lines = [
        f"status: {report.status}",
        f"iso: {report.iso_path}",
        f"target: {report.target_device} ({report.target_model})",
        f"name: {report.volume_name} ({report.label_status})",
        f"ejected: {'yes' if report.ejected else 'no'}",
        f"command: {' '.join(report.caligula_argv)}",
    ]
    if report.iso_sha256 is not None:
        lines.insert(2, f"sha256: {report.iso_sha256}")
    stdout.write("\n".join(lines) + "\n")
    return EXIT_OK


def present_error(
    *,
    error: BurnError,
    json_output: bool,
    stdout: TextIO,
    stderr: TextIO,
) -> int:
    """Render a typed BurnError and return its mapped exit code."""
    code, message, exit_code, details = _error_details(error=error)
    if json_output:
        payload: dict[str, Any] = {
            "status": "error",
            "code": code,
            "message": message,
            "exitCode": exit_code,
        }
        if details:
            payload["details"] = details
        _write_json(stream=stdout, payload=payload)
        return exit_code

    stderr.write(f"{code}: {message}\n")
    return exit_code


__all__ = ("present_error", "present_help", "present_report")
