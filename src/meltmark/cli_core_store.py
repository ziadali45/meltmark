"""Core-storage commands: stores, batches with shelf-life
expiry, humidity readings and the storage report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import core_store, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import QUANTITY_ARG as _QUANTITY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_CORE_STORE_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "register a core store with humidity and shelf life",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--humidity-max-bp", {"type": int, "default": 6000}),
        ("--shelf-life-days", {"type": int, "default": 14}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list core stores",
        ("--status", {"choices": specs.CORE_STORE_STATUSES}),
        ("--as-of", _EMPTY),
    ),
    ("show", "show a store with batches and readings", "code", ("--as-of", _EMPTY)),
    (
        "status",
        "open, close or retire a store",
        "code",
        ("--status", {"required": True, "choices": specs.CORE_STORE_STATUSES}),
    ),
    (
        "batch-store",
        "store a batch of made cores",
        ("--code", _REQ),
        ("--store", _REQ),
        ("--part", _REQ),
        _QUANTITY,
        ("--stored-on", _EMPTY),
    ),
    (
        "batch-status",
        "issue, bake or scrap a core batch",
        "code",
        ("--status", {"required": True, "choices": specs.CORE_BATCH_STATUSES}),
    ),
    (
        "reading-record",
        "record a humidity reading",
        ("--code", _REQ),
        ("--store", _REQ),
        ("--humidity-bp", {"required": True, "type": int}),
        ("--temperature-c", {"type": int, "default": 0}),
        ("--read-on", _EMPTY),
    ),
    ("report", "core storage report", ("--as-of", _EMPTY)),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        core_store.register_store(
            s,
            c.actor,
            a.code,
            a.name,
            humidity_max_bp=a.humidity_max_bp,
            shelf_life_days=a.shelf_life_days,
            notes=a.notes,
        )
    )


def _batch_store(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        core_store.store_batch(
            s,
            c.actor,
            a.code,
            a.store,
            a.part,
            a.quantity,
            stored_on=a.stored_on or None,
        )
    )


def _reading_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = core_store.record_reading(
        s,
        c.actor,
        a.code,
        a.store,
        a.humidity_bp,
        temperature_c=a.temperature_c,
        read_on=a.read_on or None,
    )
    return result, 1 if result["recorded_reading"]["verdict"] == "action_required" else 0


_CORE_STORE_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"stores": core_store.core_stores(s, a.status, a.as_of or None)}),
    "show": lambda s, c, a: ok(core_store.core_store(s, a.code, a.as_of or None)),
    "status": lambda s, c, a: ok(core_store.set_store_status(s, c.actor, a.code, a.status)),
    "batch-store": _batch_store,
    "batch-status": lambda s, c, a: ok(core_store.set_batch_status(s, c.actor, a.code, a.status)),
    "reading-record": _reading_record,
    "report": lambda s, c, a: ok(core_store.core_store_report(s, a.as_of or None)),
}

register = group_register(
    "core-store",
    "core storage",
    "core_store_command",
    _CORE_STORE_COMMANDS,
    _CORE_STORE_ACTIONS,
)
