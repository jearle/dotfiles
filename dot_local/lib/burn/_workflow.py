"""Decide-then-act workflow for planning and executing USB ISO burns."""

from __future__ import annotations

from pathlib import Path
from typing import TextIO, assert_never

from ._constants import (
    BIN_CALIGULA,
    BIN_DISKUTIL,
    BIN_EJECT,
    BIN_UMOUNT,
    BIN_XORRISO,
    LABEL_STATUS_PLANNED,
    LABEL_STATUS_READONLY_ISO9660,
    LABEL_STATUS_STAMPED_IN_ISO,
    PLATFORM_DARWIN,
    REPORT_STATUS_BURNED,
    REPORT_STATUS_DRY_RUN,
)
from ._disk import resolve_removable_disk
from ._errors import (
    BurnError,
    BurnInterrupted,
    CommandFailed,
    ConfirmationDeclined,
    ConfirmationRequired,
    IsoNotFound,
    SeedNotFound,
    Sha256Mismatch,
    ToolMissing,
)
from ._result import Err, Ok, Result
from ._types import BurnConfig, BurnDependencies, BurnPlan, BurnReport

_CONFIRM_TOKENS = frozenset(("y", "yes"))


def _build_caligula_argv(
    *,
    iso_path: Path,
    whole_disk: str,
    sha256: str | None,
) -> tuple[str, ...]:
    hash_arg = sha256 if sha256 is not None else "skip"
    return (
        BIN_CALIGULA,
        "burn",
        "--force",
        "--compression",
        "auto",
        "--root",
        "always",
        "--hash",
        hash_arg,
        "-o",
        whole_disk,
        str(iso_path),
    )


def plan_burn(
    *,
    config: BurnConfig,
    deps: BurnDependencies,
) -> Result[BurnPlan, BurnError]:
    """Validate all inputs, resolve the removable disk, and build an immutable plan."""
    iso_exists = deps.fs.is_file(path=config.iso_path)
    if not iso_exists:
        return Err(error=IsoNotFound(path=str(config.iso_path)))

    if config.seed_dir is not None:
        seed_exists = deps.fs.is_dir(path=config.seed_dir)
        if not seed_exists:
            return Err(error=SeedNotFound(path=str(config.seed_dir)))

    verified_sha256: str | None = None
    if config.sha256 is not None:
        actual_sha256 = deps.fs.compute_sha256(path=config.iso_path)
        matches = actual_sha256.lower() == config.sha256.lower()
        if not matches:
            return Err(
                error=Sha256Mismatch(
                    path=str(config.iso_path),
                    expected=config.sha256.lower(),
                    actual=actual_sha256.lower(),
                )
            )
        verified_sha256 = actual_sha256.lower()

    target_result = resolve_removable_disk(
        volume_path=config.volume_path,
        platform=deps.platform,
        runner=deps.runner,
    )
    match target_result:
        case Ok(value=target):
            pass
        case Err(error=error):
            return Err(error=error)
        case _:
            assert_never(target_result)

    caligula_path = deps.runner.which(binary=BIN_CALIGULA)
    if caligula_path is None:
        hint = "run chezmoi update (installs github:ifd3f/caligula via mise)"
        return Err(error=ToolMissing(tool=BIN_CALIGULA, install_hint=hint))

    if config.seed_dir is not None:
        xorriso_path = deps.runner.which(binary=BIN_XORRISO)
        if xorriso_path is None:
            hint = "brew install xorriso (or apt-get install xorriso)"
            return Err(error=ToolMissing(tool=BIN_XORRISO, install_hint=hint))

    caligula_hash = None if config.seed_dir is not None else verified_sha256
    caligula_argv = _build_caligula_argv(
        iso_path=config.iso_path,
        whole_disk=target.whole_disk,
        sha256=caligula_hash,
    )

    planned: list[str] = ["verify-iso", "resolve-removable-disk"]
    if verified_sha256 is not None:
        planned.append("verify-sha256")
    if config.seed_dir is not None:
        planned.append("remaster-seeded-iso")
    planned.extend(["unmount-disk", "caligula-burn", "apply-volume-name"])
    if config.eject:
        planned.append("eject-disk")

    plan = BurnPlan(
        iso_path=config.iso_path,
        iso_sha256=verified_sha256,
        target=target,
        volume_name=config.volume_name,
        seed_dir=config.seed_dir,
        eject=config.eject,
        caligula_argv=caligula_argv,
        planned_steps=tuple(planned),
    )
    return Ok(value=plan)


def _format_size_gb(*, size_bytes: int | None) -> str:
    if size_bytes is None:
        return "unknown size"
    gb = size_bytes / (1000 * 1000 * 1000)
    return f"{gb:.1f} GB"


def _confirm_burn(
    *,
    plan: BurnPlan,
    config: BurnConfig,
    deps: BurnDependencies,
    stdin_is_tty: bool,
) -> Result[None, BurnError]:
    if config.yes:
        return Ok(value=None)
    if not stdin_is_tty:
        return Err(error=ConfirmationRequired(device=plan.target.whole_disk))

    size_label = _format_size_gb(size_bytes=plan.target.size_bytes)
    message = (
        f"Erase {plan.target.whole_disk} ({plan.target.model}, {size_label}) "
        f"and burn {plan.iso_path.name} [label={plan.volume_name}]? [y/N]: "
    )
    answer = deps.prompt.read_confirmation(message=message)
    if answer is None:
        return Err(error=ConfirmationDeclined(device=plan.target.whole_disk))
    accepted = answer.strip().lower() in _CONFIRM_TOKENS
    if not accepted:
        return Err(error=ConfirmationDeclined(device=plan.target.whole_disk))
    return Ok(value=None)


def _build_seed_iso(
    *,
    plan: BurnPlan,
    temp_iso: Path,
    deps: BurnDependencies,
) -> Result[Path, CommandFailed]:
    assert plan.seed_dir is not None
    xorriso_argv = (
        BIN_XORRISO,
        "-indev",
        str(plan.iso_path),
        "-outdev",
        str(temp_iso),
        "-volid",
        plan.volume_name,
        "-map",
        str(plan.seed_dir),
        "/",
        "-boot_image",
        "any",
        "replay",
    )
    res = deps.runner.run_capture(argv=xorriso_argv)
    if res.exit_code != 0:
        return Err(
            error=CommandFailed(
                step="remaster-seeded-iso",
                argv=xorriso_argv,
                exit_code=res.exit_code,
                stderr=res.stderr.strip(),
            )
        )
    return Ok(value=temp_iso)


def _unmount_disk(*, plan: BurnPlan, deps: BurnDependencies) -> Result[None, CommandFailed]:
    if deps.platform == PLATFORM_DARWIN:
        argv = (BIN_DISKUTIL, "unmountDisk", plan.target.whole_disk)
    else:
        argv = (BIN_UMOUNT, plan.target.volume_path)
    res = deps.runner.run_capture(argv=argv)
    if res.exit_code != 0:
        return Err(
            error=CommandFailed(
                step="unmount-disk",
                argv=argv,
                exit_code=res.exit_code,
                stderr=res.stderr.strip(),
            )
        )
    return Ok(value=None)


def _eject_disk(*, plan: BurnPlan, deps: BurnDependencies) -> Result[None, CommandFailed]:
    if deps.platform == PLATFORM_DARWIN:
        argv = (BIN_DISKUTIL, "eject", plan.target.whole_disk)
    else:
        argv = (BIN_EJECT, plan.target.whole_disk)
    res = deps.runner.run_capture(argv=argv)
    if res.exit_code != 0:
        return Err(
            error=CommandFailed(
                step="eject-disk",
                argv=argv,
                exit_code=res.exit_code,
                stderr=res.stderr.strip(),
            )
        )
    return Ok(value=None)


def execute_burn(
    *,
    plan: BurnPlan,
    config: BurnConfig,
    deps: BurnDependencies,
    stderr: TextIO,
    stdin_is_tty: bool,
) -> Result[BurnReport, BurnError]:
    """Execute a validated BurnPlan in straight-line order."""
    if config.dry_run:
        label_status = LABEL_STATUS_STAMPED_IN_ISO if plan.seed_dir is not None else LABEL_STATUS_PLANNED
        report = BurnReport(
            status=REPORT_STATUS_DRY_RUN,
            iso_path=str(plan.iso_path),
            iso_sha256=plan.iso_sha256,
            target_device=plan.target.whole_disk,
            target_model=plan.target.model,
            volume_name=plan.volume_name,
            label_status=label_status,
            label_note=None,
            ejected=False,
            steps=plan.planned_steps,
            caligula_argv=plan.caligula_argv,
        )
        return Ok(value=report)

    confirm_result = _confirm_burn(
        plan=plan,
        config=config,
        deps=deps,
        stdin_is_tty=stdin_is_tty,
    )
    match confirm_result:
        case Ok():
            pass
        case Err(error=error):
            return Err(error=error)
        case _:
            assert_never(confirm_result)

    completed: list[str] = ["verify-iso", "resolve-removable-disk"]
    if plan.iso_sha256 is not None:
        completed.append("verify-sha256")

    temp_iso_path: Path | None = None
    burn_iso_path = plan.iso_path
    caligula_argv = plan.caligula_argv

    try:
        if plan.seed_dir is not None:
            temp_iso_path = deps.fs.make_temp_iso_path()
            stderr.write(f"remastering seeded ISO with label {plan.volume_name}...\n")
            seed_result = _build_seed_iso(plan=plan, temp_iso=temp_iso_path, deps=deps)
            match seed_result:
                case Ok(value=remastered):
                    burn_iso_path = remastered
                    caligula_argv = _build_caligula_argv(
                        iso_path=burn_iso_path,
                        whole_disk=plan.target.whole_disk,
                        sha256=None,
                    )
                    completed.append("remaster-seeded-iso")
                case Err(error=cause):
                    return Err(error=BurnInterrupted(completed_steps=tuple(completed), cause=cause))
                case _:
                    assert_never(seed_result)

        stderr.write(f"unmounting {plan.target.whole_disk}...\n")
        unmount_result = _unmount_disk(plan=plan, deps=deps)
        match unmount_result:
            case Ok():
                completed.append("unmount-disk")
            case Err(error=cause):
                return Err(error=BurnInterrupted(completed_steps=tuple(completed), cause=cause))
            case _:
                assert_never(unmount_result)

        stderr.write(f"burning {burn_iso_path.name} -> {plan.target.whole_disk} via caligula...\n")
        burn_exit = deps.runner.run_interactive(argv=caligula_argv)
        if burn_exit != 0:
            cause = CommandFailed(
                step="caligula-burn",
                argv=caligula_argv,
                exit_code=burn_exit,
                stderr="caligula exited nonzero",
            )
            return Err(error=BurnInterrupted(completed_steps=tuple(completed), cause=cause))
        completed.append("caligula-burn")

        if plan.seed_dir is not None:
            label_status = LABEL_STATUS_STAMPED_IN_ISO
            label_note: str | None = None
        else:
            label_status = LABEL_STATUS_READONLY_ISO9660
            label_note = (
                "ISO9660 volume label is read-only after raw burn; "
                "pass --seed <dir> to stamp --name into a remastered ISO"
            )
            stderr.write(f"note: {label_note}\n")
        completed.append("apply-volume-name")

        ejected = False
        if plan.eject:
            stderr.write(f"ejecting {plan.target.whole_disk}...\n")
            eject_result = _eject_disk(plan=plan, deps=deps)
            match eject_result:
                case Ok():
                    ejected = True
                    completed.append("eject-disk")
                case Err(error=cause):
                    return Err(error=BurnInterrupted(completed_steps=tuple(completed), cause=cause))
                case _:
                    assert_never(eject_result)

        report = BurnReport(
            status=REPORT_STATUS_BURNED,
            iso_path=str(plan.iso_path),
            iso_sha256=plan.iso_sha256,
            target_device=plan.target.whole_disk,
            target_model=plan.target.model,
            volume_name=plan.volume_name,
            label_status=label_status,
            label_note=label_note,
            ejected=ejected,
            steps=tuple(completed),
            caligula_argv=caligula_argv,
        )
        return Ok(value=report)
    finally:
        if temp_iso_path is not None:
            deps.fs.remove_file_if_exists(path=temp_iso_path)


__all__ = ("execute_burn", "plan_burn")
