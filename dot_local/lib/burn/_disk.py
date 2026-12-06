"""Removable-disk resolution and internal-disk refusal guards (macOS & Linux)."""

from __future__ import annotations

import json
import plistlib
from typing import Any

from ._constants import (
    BIN_DISKUTIL,
    BIN_FINDMNT,
    BIN_LSBLK,
    PLATFORM_DARWIN,
    PLATFORM_LINUX,
)
from ._errors import InternalDiskRefused, UnsupportedPlatform, VolumeNotFound
from ._result import Err, Ok, Result
from ._types import ProcessRunner, TargetDevice

type ResolveDiskError = UnsupportedPlatform | VolumeNotFound | InternalDiskRefused


def _parse_plist_bytes(*, raw_text: str) -> dict[str, Any] | None:
    try:
        parsed = plistlib.loads(raw_text.encode("utf-8"))
    except (plistlib.InvalidFileException, ValueError):
        return None
    if not isinstance(parsed, dict):
        return None
    return parsed


def _resolve_darwin(*, volume_path: str, runner: ProcessRunner) -> Result[TargetDevice, ResolveDiskError]:
    vol_result = runner.run_capture(argv=(BIN_DISKUTIL, "info", "-plist", volume_path))
    vol_failed = vol_result.exit_code != 0
    if vol_failed:
        detail = vol_result.stderr.strip() or vol_result.stdout.strip() or "diskutil info failed"
        return Err(error=VolumeNotFound(volume=volume_path, detail=detail))

    vol_info = _parse_plist_bytes(raw_text=vol_result.stdout)
    if vol_info is None:
        return Err(error=VolumeNotFound(volume=volume_path, detail="invalid diskutil plist output"))

    parent_whole = vol_info.get("ParentWholeDisk") or vol_info.get("DeviceIdentifier")
    has_parent = isinstance(parent_whole, str) and len(parent_whole) > 0
    if not has_parent:
        return Err(error=VolumeNotFound(volume=volume_path, detail="missing ParentWholeDisk"))

    whole_disk = f"/dev/{parent_whole}" if not parent_whole.startswith("/dev/") else parent_whole
    raw_disk = whole_disk.replace("/dev/disk", "/dev/rdisk", 1)

    disk_result = runner.run_capture(argv=(BIN_DISKUTIL, "info", "-plist", whole_disk))
    disk_failed = disk_result.exit_code != 0
    if disk_failed:
        detail = disk_result.stderr.strip() or f"unable to inspect {whole_disk}"
        return Err(error=VolumeNotFound(volume=volume_path, detail=detail))

    disk_info = _parse_plist_bytes(raw_text=disk_result.stdout)
    if disk_info is None:
        return Err(error=VolumeNotFound(volume=volume_path, detail="invalid whole-disk plist"))

    is_internal = bool(disk_info.get("Internal", True))
    is_removable_media = bool(disk_info.get("RemovableMediaOrExternalDevice", False))
    protocol = str(disk_info.get("BusProtocol", "unknown"))
    model = str(disk_info.get("MediaName") or disk_info.get("IORegistryEntryName") or "Unknown USB")
    size_raw = disk_info.get("TotalSize")
    size_bytes = int(size_raw) if isinstance(size_raw, int) else None

    if is_internal:
        reason = f"{whole_disk} is marked Internal=true (protocol={protocol})"
        return Err(error=InternalDiskRefused(volume=volume_path, device=whole_disk, reason=reason))

    is_usb = protocol.upper() == "USB"
    is_allowed_external = is_removable_media or is_usb
    if not is_allowed_external:
        reason = f"{whole_disk} is not removable or external USB (protocol={protocol})"
        return Err(error=InternalDiskRefused(volume=volume_path, device=whole_disk, reason=reason))

    device = TargetDevice(
        volume_path=volume_path,
        whole_disk=whole_disk,
        raw_disk=raw_disk,
        model=model,
        size_bytes=size_bytes,
        protocol=protocol,
        is_internal=False,
        is_removable=True,
    )
    return Ok(value=device)


def _resolve_linux(*, volume_path: str, runner: ProcessRunner) -> Result[TargetDevice, ResolveDiskError]:
    is_block_dev = volume_path.startswith("/dev/")
    if is_block_dev:
        source_dev = volume_path
    else:
        mnt_result = runner.run_capture(argv=(BIN_FINDMNT, "-n", "-o", "SOURCE", "--target", volume_path))
        mnt_failed = mnt_result.exit_code != 0 or len(mnt_result.stdout.strip()) == 0
        if mnt_failed:
            detail = mnt_result.stderr.strip() or "mountpoint not found"
            return Err(error=VolumeNotFound(volume=volume_path, detail=detail))
        source_dev = mnt_result.stdout.strip().splitlines()[0]

    lsblk_argv = (BIN_LSBLK, "-J", "-b", "-n", "-o", "NAME,PKNAME,RM,TRAN,SIZE,MODEL", source_dev)
    lsblk_result = runner.run_capture(argv=lsblk_argv)
    lsblk_failed = lsblk_result.exit_code != 0
    if lsblk_failed:
        detail = lsblk_result.stderr.strip() or f"lsblk failed for {source_dev}"
        return Err(error=VolumeNotFound(volume=volume_path, detail=detail))

    try:
        parsed = json.loads(lsblk_result.stdout)
    except json.JSONDecodeError:
        return Err(error=VolumeNotFound(volume=volume_path, detail="invalid lsblk JSON output"))

    devices = parsed.get("blockdevices")
    has_devices = isinstance(devices, list) and len(devices) > 0
    if not has_devices:
        return Err(error=VolumeNotFound(volume=volume_path, detail=f"no block device for {source_dev}"))

    entry = devices[0]
    pkname = entry.get("pkname")
    disk_name = str(pkname) if pkname else str(entry.get("name", ""))
    if not disk_name:
        return Err(error=VolumeNotFound(volume=volume_path, detail="unable to determine parent disk"))

    whole_disk = f"/dev/{disk_name}"
    parent_argv = (BIN_LSBLK, "-J", "-b", "-d", "-o", "NAME,RM,TRAN,SIZE,MODEL", whole_disk)
    parent_result = runner.run_capture(argv=parent_argv)
    parent_failed = parent_result.exit_code != 0
    if parent_failed:
        detail = parent_result.stderr.strip() or f"unable to inspect {whole_disk}"
        return Err(error=VolumeNotFound(volume=volume_path, detail=detail))

    try:
        parent_parsed = json.loads(parent_result.stdout)
    except json.JSONDecodeError:
        return Err(error=VolumeNotFound(volume=volume_path, detail="invalid parent lsblk JSON"))

    parent_devices = parent_parsed.get("blockdevices")
    has_parent = isinstance(parent_devices, list) and len(parent_devices) > 0
    if not has_parent:
        return Err(error=VolumeNotFound(volume=volume_path, detail=f"no parent disk for {whole_disk}"))

    parent_entry = parent_devices[0]
    rm_raw = parent_entry.get("rm")
    is_removable = rm_raw is True or str(rm_raw) == "1"
    protocol = str(parent_entry.get("tran") or "unknown")
    is_usb = protocol.lower() == "usb"
    is_allowed = is_removable or is_usb
    if not is_allowed:
        reason = f"{whole_disk} is not removable (rm={rm_raw}, tran={protocol})"
        return Err(error=InternalDiskRefused(volume=volume_path, device=whole_disk, reason=reason))

    model = str(parent_entry.get("model") or "Unknown USB").strip()
    size_raw = parent_entry.get("size")
    size_bytes = int(size_raw) if isinstance(size_raw, int) else None

    device = TargetDevice(
        volume_path=volume_path,
        whole_disk=whole_disk,
        raw_disk=whole_disk,
        model=model,
        size_bytes=size_bytes,
        protocol=protocol,
        is_internal=False,
        is_removable=True,
    )
    return Ok(value=device)


def resolve_removable_disk(
    *,
    volume_path: str,
    platform: str,
    runner: ProcessRunner,
) -> Result[TargetDevice, ResolveDiskError]:
    """Resolve a volume path to a verified removable physical disk."""
    if platform == PLATFORM_DARWIN:
        return _resolve_darwin(volume_path=volume_path, runner=runner)
    if platform == PLATFORM_LINUX:
        return _resolve_linux(volume_path=volume_path, runner=runner)
    return Err(error=UnsupportedPlatform(platform=platform))


__all__ = ("ResolveDiskError", "resolve_removable_disk")
