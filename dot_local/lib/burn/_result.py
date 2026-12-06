"""Typed Result primitives for expected failures."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")
E = TypeVar("E")


@dataclass(frozen=True, slots=True, kw_only=True)
class Ok(Generic[T]):
    value: T


@dataclass(frozen=True, slots=True, kw_only=True)
class Err(Generic[E]):
    error: E


type Result[TVal, TErr] = Ok[TVal] | Err[TErr]

__all__ = ("Err", "Ok", "Result")
