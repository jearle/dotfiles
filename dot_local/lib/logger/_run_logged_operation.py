"""Logged operation wrapper matching @odva/util-logger's runLoggedOperation."""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable, TypeVar

from ._logger import Logger

T = TypeVar("T")


def run_logged_operation(
    *,
    logger: Logger,
    name: str,
    work: Callable[[Logger], T],
    operation_id: str | None = None,
    attributes: dict[str, Any] | None = None,
) -> T:
    """Log operation started, then finished or failed with durationMs."""
    op_id = operation_id if operation_id is not None else str(uuid.uuid4())
    bindings: dict[str, Any] = {"operation": name, "operationId": op_id}
    if attributes:
        bindings.update(attributes)
    op_logger = logger.child(**bindings)
    started = time.monotonic()
    op_logger.info("operation started")
    try:
        result = work(op_logger)
    except BaseException as error:
        duration_ms = round((time.monotonic() - started) * 1000)
        op_logger.error("operation failed", durationMs=duration_ms, err=str(error))
        raise
    duration_ms = round((time.monotonic() - started) * 1000)
    op_logger.info("operation finished", durationMs=duration_ms)
    return result


__all__ = ("run_logged_operation",)
