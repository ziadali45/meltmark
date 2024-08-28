"""Warehouse commands: bins, putaway/picking, dispatch staging,
ageing and capacity. Money options parse as exact cents."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import Any

from meltmark import specs, stock_cover, stock_velocity, warehouse, warehouse_abc
from meltmark.cli_common import Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_cents

_Action = Callable[[Store, Config, argparse.Namespace], tuple[Any, int]]
_REQ = {"required": True}
_EMPTY = {"default": ""}


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    wh = group_subparsers(sub, "warehouse", "finished-goods warehouse", "warehouse_command")
    add_command(wh, "bin-add", "create a warehouse bin", ("--code", _REQ),
                ("--capacity", {"required": True, "type": int}),
                ("--zone", _EMPTY), ("--aisle", _EMPTY),
                ("--level", {"type": int, "default": 0}))  # fmt: skip
    add_command(wh, "bin-list", "list bins with utilisation",
                ("--status", {"choices": specs.BIN_STATUSES}), "--zone")  # fmt: skip
    add_command(wh, "bin-set-status", "block, reactivate or retire a bin", "code",
                ("status", {"choices": specs.BIN_STATUSES}))  # fmt: skip
    add_command(wh, "putaway", "put finished castings into a bin", ("--code", _REQ),
                ("--part", _REQ), ("--quantity", {"required": True, "type": int}),
                ("--bin", _REQ), ("--revision", _EMPTY), ("--lot", _EMPTY),
                ("--unit-cost", {"default": "0"}), "--received-on")  # fmt: skip
    add_command(wh, "stock-list", "list finished stock", "--part", "--revision",
                ("--status", {"choices": specs.STOCK_STATUSES}), "--bin")  # fmt: skip
    add_command(wh, "stock-show", "show a stock line and its movements", "code")
    add_command(wh, "move", "move a stock line to another bin", "code",
                ("--to-bin", _REQ), ("--movement", _REQ))  # fmt: skip
    add_command(wh, "pick", "pick castings off the shelf", "code",
                ("--quantity", {"required": True, "type": int}),
                ("--movement", _REQ), ("--notes", _EMPTY))  # fmt: skip
    add_command(wh, "quarantine", "quarantine a stock line", "code", ("--movement", _REQ))
    add_command(wh, "release", "release a quarantined stock line", "code",
                ("--movement", _REQ))  # fmt: skip
    add_command(wh, "stage", "stage stock for a draft shipment", ("--code", _REQ),
                ("--shipment", _REQ), ("--stock", _REQ),
                ("--quantity", {"required": True, "type": int}), "--staged-on")  # fmt: skip
    add_command(wh, "staging-list", "list dispatch staging", "--shipment",
                ("--status", {"choices": specs.STAGING_STATUSES}))  # fmt: skip
    add_command(wh, "staging-cancel", "release a staging reservation", "code")
    add_command(wh, "staging-dispatch", "dispatch staged castings off the shelf", "code")
    add_command(wh, "ageing", "finished stock ageing buckets", "--as-of")
    add_command(wh, "report", "warehouse capacity and stock report", "--as-of")
    add_command(wh, "abc", "ABC value classification for cycle-count targeting")
    add_command(wh, "cover", "finished stock cover against open orders")
    add_command(wh, "velocity", "stock movement velocity by month and kind")
    return {"warehouse": dispatcher(_ACTIONS, "warehouse_command")}


_ACTIONS: dict[str, _Action] = {
    "bin-add": lambda s, c, a: ok(
        warehouse.create_bin(s, c.actor, a.code, a.capacity, a.zone, a.aisle, a.level)
    ),
    "bin-list": lambda s, c, a: ok({"bins": warehouse.list_bins(s, a.status, a.zone)}),
    "bin-set-status": lambda s, c, a: ok(warehouse.set_bin_status(s, c.actor, a.code, a.status)),
    "putaway": lambda s, c, a: ok(
        warehouse.putaway(
            s,
            c.actor,
            a.code,
            a.part,
            a.quantity,
            a.bin,
            revision=a.revision,
            lot_code=a.lot,
            unit_cost_cents=parse_cents(a.unit_cost),
            received_on=a.received_on,
        )
    ),
    "stock-list": lambda s, c, a: ok(
        {"stock": warehouse.list_stock(s, a.part, a.revision, a.status, a.bin)}
    ),
    "stock-show": lambda s, c, a: ok(warehouse.get_stock(s, a.code)),
    "move": lambda s, c, a: ok(warehouse.move_stock(s, c.actor, a.code, a.to_bin, a.movement)),
    "pick": lambda s, c, a: ok(
        warehouse.pick_stock(s, c.actor, a.code, a.quantity, a.movement, a.notes)
    ),
    "quarantine": lambda s, c, a: ok(
        warehouse.set_stock_quarantine(s, c.actor, a.code, True, a.movement)
    ),
    "release": lambda s, c, a: ok(
        warehouse.set_stock_quarantine(s, c.actor, a.code, False, a.movement)
    ),
    "stage": lambda s, c, a: ok(
        warehouse.stage_for_shipment(
            s, c.actor, a.code, a.shipment, a.stock, a.quantity, a.staged_on
        )
    ),
    "staging-list": lambda s, c, a: ok(
        {"staging": warehouse.list_staging(s, a.shipment, a.status)}
    ),
    "staging-cancel": lambda s, c, a: ok(warehouse.cancel_staging(s, c.actor, a.code)),
    "staging-dispatch": lambda s, c, a: ok(warehouse.dispatch_staging(s, c.actor, a.code)),
    "ageing": lambda s, c, a: ok(warehouse.stock_ageing(s, a.as_of)),
    "report": lambda s, c, a: ok(warehouse.warehouse_report(s, a.as_of)),
    "abc": lambda s, c, a: ok(warehouse_abc.abc_report(s)),
    "cover": lambda s, c, a: ok(stock_cover.stock_cover(s)),
    "velocity": lambda s, c, a: ok(stock_velocity.stock_velocity(s)),
}
