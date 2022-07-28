"""Shared CLI plumbing: the handler signature every command group returns
from its register function, and KEY=VALUE argument parsing."""

import argparse
from collections.abc import Callable
from typing import Any

from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store

# A handler returns (payload, exit_code); main renders and exits with it.
Handler = Callable[[Store, Config, argparse.Namespace], tuple[Any, int]]


def parse_assignments(items: list[str], what: str) -> dict[str, str]:
    """Parse KEY=VALUE arguments, refusing malformed entries and duplicates
    instead of silently letting a later value overwrite an earlier one."""
    parsed: dict[str, str] = {}
    for item in items:
        key, sep, value = item.partition("=")
        if not sep or not key.strip() or not value.strip():
            raise ValidationError(f"{what} entry must be KEY=VALUE, got {item!r}")
        key = key.strip()
        if key in parsed:
            raise ValidationError(f"{what} entry {key!r} given twice")
        parsed[key] = value.strip()
    return parsed
