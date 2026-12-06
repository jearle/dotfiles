"""Command-line argument parser and help formatter for the burn CLI."""

from __future__ import annotations

from pathlib import Path

from ._constants import (
    COMMAND_NAME,
    DEFAULT_DRY_RUN,
    DEFAULT_EJECT,
    DEFAULT_JSON,
    DEFAULT_YES,
    MAX_VOLUME_NAME_LENGTH,
    OPT_DRY_RUN,
    OPT_EJECT,
    OPT_HELP,
    OPT_HELP_SHORT,
    OPT_ISO,
    OPT_JSON,
    OPT_NAME,
    OPT_NO_EJECT,
    OPT_SEED,
    OPT_SHA256,
    OPT_VOLUME,
    OPT_YES,
    SHA256_HEX_LENGTH,
)
from ._errors import Sha256Invalid, UsageError
from ._result import Err, Ok, Result
from ._types import BurnConfig, HelpRequested

type ParseError = UsageError | Sha256Invalid
type ParseOutcome = BurnConfig | HelpRequested

_VALUE_OPTIONS = frozenset((OPT_ISO, OPT_VOLUME, OPT_NAME, OPT_SHA256, OPT_SEED))
_HEX_CHARS = frozenset("0123456789abcdefABCDEF")


def detect_json_mode(*, argv: tuple[str, ...]) -> bool:
    """Detect --json before full parsing so parse/help outcomes honor it."""
    for token in argv:
        is_json_flag = token == OPT_JSON or token == f"{OPT_JSON}=true"
        if is_json_flag:
            return True
    return DEFAULT_JSON


def format_help() -> str:
    """Format CLI help text directly from option and default constants."""
    eject_default = "enabled" if DEFAULT_EJECT else "disabled"
    return (
        f"Usage: {COMMAND_NAME} {OPT_ISO} <path> {OPT_VOLUME} <path> {OPT_NAME} <label> [options]\n"
        "\n"
        "Burn an ISO or disk image to a removable USB drive using caligula with\n"
        "Balena Etcher-style safety guards, read-back verification, and eject.\n"
        "\n"
        "Required options:\n"
        f"  {OPT_ISO} <path>         Path to .iso, .img, or compressed image (.xz/.gz/.zst)\n"
        f"  {OPT_VOLUME} <path>      Mounted removable volume (e.g. '/Volumes/SANDISK USB')\n"
        f"  {OPT_NAME} <label>       Target volume label (1-{MAX_VOLUME_NAME_LENGTH} chars)\n"
        "\n"
        "Optional flags:\n"
        f"  {OPT_SHA256} <hex>       Expected 64-char SHA-256 digest of the ISO\n"
        f"  {OPT_SEED} <dir>         Seed directory to bake into a remastered ISO via xorriso\n"
        f"  {OPT_EJECT}              Safely eject drive after verify (default: {eject_default})\n"
        f"  {OPT_NO_EJECT}           Leave drive attached after verify\n"
        f"  {OPT_DRY_RUN}            Resolve disk and print plan without writing\n"
        f"  {OPT_YES}                Skip interactive confirmation prompt\n"
        f"  {OPT_JSON}               Emit 1 JSON document to stdout\n"
        f"  {OPT_HELP}, {OPT_HELP_SHORT}           Show this help message and exit\n"
    )


def _is_valid_sha256(*, digest: str) -> bool:
    has_expected_length = len(digest) == SHA256_HEX_LENGTH
    if not has_expected_length:
        return False
    all_hex = all(char in _HEX_CHARS for char in digest)
    return all_hex


def _parse_bool_flag_value(*, flag: str, raw_value: str) -> Result[bool, UsageError]:
    normalized = raw_value.lower()
    if normalized == "true":
        return Ok(value=True)
    if normalized == "false":
        return Ok(value=False)
    return Err(error=UsageError(message=f"invalid boolean value for {flag}: {raw_value}"))


def parse_args(*, argv: tuple[str, ...]) -> Result[ParseOutcome, ParseError]:
    """Parse explicit named flags into a typed BurnConfig or HelpRequested."""
    json_mode = detect_json_mode(argv=argv)
    has_help = OPT_HELP in argv or OPT_HELP_SHORT in argv
    if has_help:
        return Ok(value=HelpRequested(json_output=json_mode, help_text=format_help()))

    values: dict[str, str] = {}
    eject_flag: bool | None = None
    no_eject_flag: bool = False
    dry_run: bool = DEFAULT_DRY_RUN
    yes: bool = DEFAULT_YES
    json_output: bool = DEFAULT_JSON

    index = 0
    total = len(argv)
    while index < total:
        token = argv[index]
        is_option = token.startswith("-")
        if not is_option:
            message = f"unexpected positional argument: {token} (use explicit --flags)"
            return Err(error=UsageError(message=message))

        if "=" in token:
            flag, inline_value = token.split("=", 1)
            has_inline = True
        else:
            flag = token
            inline_value = ""
            has_inline = False

        if flag in _VALUE_OPTIONS:
            if has_inline:
                raw_value = inline_value
            else:
                next_index = index + 1
                missing_value = next_index >= total or argv[next_index].startswith("--")
                if missing_value:
                    return Err(error=UsageError(message=f"option {flag} requires a value"))
                raw_value = argv[next_index]
                index = next_index

            is_empty_value = len(raw_value.strip()) == 0
            if is_empty_value:
                return Err(error=UsageError(message=f"option {flag} cannot be empty"))

            already_set = flag in values
            if already_set:
                return Err(error=UsageError(message=f"option {flag} specified more than once"))
            values[flag] = raw_value
            index += 1
            continue

        if flag == OPT_EJECT:
            if has_inline:
                parsed_bool = _parse_bool_flag_value(flag=flag, raw_value=inline_value)
                match parsed_bool:
                    case Ok(value=enabled):
                        eject_flag = enabled
                    case Err(error=error):
                        return Err(error=error)
            else:
                eject_flag = True
            index += 1
            continue

        if flag == OPT_NO_EJECT:
            if has_inline:
                return Err(error=UsageError(message=f"option {flag} does not take a value"))
            no_eject_flag = True
            index += 1
            continue

        if flag == OPT_DRY_RUN:
            if has_inline:
                parsed_bool = _parse_bool_flag_value(flag=flag, raw_value=inline_value)
                match parsed_bool:
                    case Ok(value=enabled):
                        dry_run = enabled
                    case Err(error=error):
                        return Err(error=error)
            else:
                dry_run = True
            index += 1
            continue

        if flag == OPT_YES:
            if has_inline:
                parsed_bool = _parse_bool_flag_value(flag=flag, raw_value=inline_value)
                match parsed_bool:
                    case Ok(value=enabled):
                        yes = enabled
                    case Err(error=error):
                        return Err(error=error)
            else:
                yes = True
            index += 1
            continue

        if flag == OPT_JSON:
            if has_inline:
                parsed_bool = _parse_bool_flag_value(flag=flag, raw_value=inline_value)
                match parsed_bool:
                    case Ok(value=enabled):
                        json_output = enabled
                    case Err(error=error):
                        return Err(error=error)
            else:
                json_output = True
            index += 1
            continue

        return Err(error=UsageError(message=f"unknown option: {flag}"))

    eject_conflict = eject_flag is True and no_eject_flag
    if eject_conflict:
        return Err(error=UsageError(message=f"{OPT_EJECT} and {OPT_NO_EJECT} cannot be combined"))

    missing_required = [opt for opt in (OPT_ISO, OPT_VOLUME, OPT_NAME) if opt not in values]
    has_missing = len(missing_required) > 0
    if has_missing:
        missing_list = ", ".join(missing_required)
        return Err(error=UsageError(message=f"missing required option(s): {missing_list}"))

    volume_name = values[OPT_NAME].strip()
    name_too_long = len(volume_name) > MAX_VOLUME_NAME_LENGTH
    if name_too_long:
        message = f"{OPT_NAME} exceeds {MAX_VOLUME_NAME_LENGTH} characters: {len(volume_name)}"
        return Err(error=UsageError(message=message))

    sha256_raw = values.get(OPT_SHA256)
    sha256_normalized: str | None = None
    if sha256_raw is not None:
        digest_valid = _is_valid_sha256(digest=sha256_raw)
        if not digest_valid:
            return Err(error=Sha256Invalid(provided=sha256_raw))
        sha256_normalized = sha256_raw.lower()

    seed_raw = values.get(OPT_SEED)
    seed_dir = Path(seed_raw).expanduser() if seed_raw is not None else None
    iso_path = Path(values[OPT_ISO]).expanduser()

    if no_eject_flag:
        eject = False
    elif eject_flag is not None:
        eject = eject_flag
    else:
        eject = DEFAULT_EJECT

    config = BurnConfig(
        iso_path=iso_path,
        volume_path=values[OPT_VOLUME],
        volume_name=volume_name,
        sha256=sha256_normalized,
        seed_dir=seed_dir,
        eject=eject,
        dry_run=dry_run,
        yes=yes,
        json_output=json_output,
    )
    return Ok(value=config)


__all__ = ("ParseError", "ParseOutcome", "detect_json_mode", "format_help", "parse_args")
