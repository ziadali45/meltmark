"""Ladle, pour, and returns commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common as cc
from meltmark import ladles, pouring, returns, specs
from meltmark.cli_common import Action, Handlers, SubParsers, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_grams

_R = cc.REQUIRED
_AT = {"help": "ISO timestamp with offset"}
_TEMP_R = {"required": True, "type": int}
_TEMP = {"type": int}


def register(
    sub: SubParsers,
) -> Handlers:
    """Register ladle and pouring commands."""
    ladle = group_subparsers(sub, "ladle", "ladles, lining life, and preheat", "ladle_command")
    add_command(
        ladle, "add", "add a ladle (capacity in kg)",
        ("--code", _R), ("--name", _R), ("--capacity-kg", _R),
        ("--lining-limit", _TEMP),
    )  # fmt: skip
    add_command(
        ladle, "list", "list ladles", ("--status", {"choices": specs.LADLE_STATUSES})
    )  # fmt: skip
    add_command(
        ladle, "set-status", "set ladle status", "code",
        ("status", {"choices": specs.LADLE_STATUSES}),
    )  # fmt: skip
    add_command(
        ladle, "preheat", "record a ladle preheat", "code",
        ("--temp-c", _TEMP_R), ("--at", _AT),
    )  # fmt: skip
    pour = group_subparsers(
        sub, "pour", "pour events linking heat, ladle, and molds", "pour_command"
    )
    add_command(
        pour, "start", "open a pour from a melted heat",
        ("--code", _R), ("--heat", _R), ("--ladle", _R),
        ("--temp-c", _TEMP), ("--at", _AT),
    )  # fmt: skip
    add_command(pour, "show", "show one pour with molds and readings", "code")
    add_command(
        pour, "list", "list pours",
        ("--status", {"choices": specs.POUR_STATUSES}), "--heat",
    )  # fmt: skip
    add_command(
        pour, "mold", "pour the next mold in sequence", "code",
        ("--mold", _R),
        ("--poured-kg", {"help": "defaults to the mold requirement"}),
        ("--temp-c", _TEMP), ("--at", _AT),
    )  # fmt: skip
    add_command(
        pour, "reading", "record a temperature reading", "code",
        ("--temp-c", _TEMP_R), "--mold", ("--at", _AT),
    )  # fmt: skip
    add_command(
        pour, "complete", "finish a pour with leftover metal (kg)", "code",
        ("--leftover-kg", {"default": "0"}), ("--at", _AT),
    )  # fmt: skip
    add_command(pour, "cancel", "cancel a pour that poured no molds", "code")
    ret = group_subparsers(sub, "returns", "leftover metal available as charge", "returns_command")
    add_command(ret, "list", "list returns stock by pour", "--alloy")
    add_command(
        ret, "use", "charge returns from a pour into a planned heat (kg)",
        ("--pour", _R), ("--heat", _R), ("--mass-kg", _R),
    )  # fmt: skip
    return {"ladle": _ladle, "pour": _pour, "returns": _returns}


def _ladle(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _LADLE[args.ladle_command](store, config, args)


def _pour(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _POUR[args.pour_command](store, config, args)


def _returns(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _RETURNS[args.returns_command](store, config, args)


def _pour_mold(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    poured = parse_grams(a.poured_kg) if a.poured_kg else None
    return ok(pouring.pour_mold(s, c.actor, a.code, a.mold, poured, a.temp_c, at=a.at))


_LADLE: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        ladles.create_ladle(s, c.actor, a.code, a.name, parse_grams(a.capacity_kg), a.lining_limit)
    ),
    "list": lambda s, c, a: ok({"ladles": ladles.list_ladles(s, a.status)}),
    "set-status": lambda s, c, a: ok(ladles.set_ladle_status(s, c.actor, a.code, a.status)),
    "preheat": lambda s, c, a: ok(ladles.record_preheat(s, c.actor, a.code, a.temp_c, at=a.at)),
}

_POUR: dict[str, Action] = {
    "start": lambda s, c, a: ok(
        pouring.start_pour(s, c.actor, a.code, a.heat, a.ladle, a.temp_c, at=a.at)
    ),
    "show": lambda s, c, a: ok(pouring.get_pour(s, a.code)),
    "list": lambda s, c, a: ok({"pours": pouring.list_pours(s, a.status, a.heat)}),
    "mold": _pour_mold,
    "reading": lambda s, c, a: ok(
        pouring.add_reading(s, c.actor, a.code, a.temp_c, mold_code=a.mold, at=a.at)
    ),
    "complete": lambda s, c, a: ok(
        pouring.complete_pour(s, c.actor, a.code, parse_grams(a.leftover_kg), at=a.at)
    ),
    "cancel": lambda s, c, a: ok(pouring.cancel_pour(s, c.actor, a.code)),
}

_RETURNS: dict[str, Action] = {
    "list": lambda s, c, a: ok({"returns": returns.list_returns(s, a.alloy)}),
    "use": lambda s, c, a: ok(
        returns.use_returns(s, c.actor, a.pour, a.heat, parse_grams(a.mass_kg))
    ),
}
