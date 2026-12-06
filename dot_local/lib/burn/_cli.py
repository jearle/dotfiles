"""Testable CLI handler orchestrating parse -> plan -> execute -> present."""

from __future__ import annotations

from typing import TextIO, assert_never

from ._parse import detect_json_mode, parse_args
from ._present import present_error, present_help, present_report
from ._result import Err, Ok
from ._types import BurnConfig, BurnDependencies, HelpRequested
from ._workflow import execute_burn, plan_burn


def run_cli(
    *,
    argv: tuple[str, ...],
    deps: BurnDependencies,
    stdout: TextIO,
    stderr: TextIO,
    stdin_is_tty: bool,
) -> int:
    """Run the burn CLI with explicit inputs and streams; never calls sys.exit."""
    json_mode = detect_json_mode(argv=argv)
    parsed = parse_args(argv=argv)
    match parsed:
        case Err(error=error):
            return present_error(error=error, json_output=json_mode, stdout=stdout, stderr=stderr)
        case Ok(value=HelpRequested() as help_req):
            return present_help(help_req=help_req, stdout=stdout)
        case Ok(value=BurnConfig() as config):
            pass
        case _:
            assert_never(parsed)

    planned = plan_burn(config=config, deps=deps)
    match planned:
        case Err(error=error):
            return present_error(
                error=error,
                json_output=config.json_output,
                stdout=stdout,
                stderr=stderr,
            )
        case Ok(value=plan):
            pass
        case _:
            assert_never(planned)

    executed = execute_burn(
        plan=plan,
        config=config,
        deps=deps,
        stderr=stderr,
        stdin_is_tty=stdin_is_tty,
    )
    match executed:
        case Err(error=error):
            return present_error(
                error=error,
                json_output=config.json_output,
                stdout=stdout,
                stderr=stderr,
            )
        case Ok(value=report):
            return present_report(report=report, json_output=config.json_output, stdout=stdout)
        case _:
            assert_never(executed)


__all__ = ("run_cli",)
