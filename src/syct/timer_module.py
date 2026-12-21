"""Backward-compatibility re-exports for the original single-module path."""

from .core import Timer
from .decorator import timer

__all__ = ["Timer", "timer"]
