"""Packaging commands: pack specs, labelled units, label checks."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import packaging, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_grams

_GROUP = "packaging"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "packaging and labelling", "packaging_command")
    add_command(grp, "spec-add", "add a pack specification", ("--code", _REQ),
                ("--part", _REQ),
                ("--kind", {"required": True, "choices": specs.PACKAGE_KINDS}),
                ("--units-per-pack", {"required": True, "type": int}),
                ("--customer", _EMPTY), ("--tare-kg", {"default": "0"}),
                ("--max-gross-kg", {"default": "0"}),
                ("--label-template", _EMPTY))  # fmt: skip
    add_command(grp, "spec-list", "list pack specifications", "--part", "--status")
    add_command(grp, "spec-status", "activate or retire a pack spec", "code",
                ("status", {"choices": ("active", "retired")}))  # fmt: skip
    add_command(grp, "pack", "pack castings into a labelled unit", ("--code", _REQ),
                ("--spec", _REQ), ("--quantity", {"required": True, "type": int}),
                ("--label-serial", _REQ), "--lot", ("--gross-kg", {"default": "0"}),
                "--packed-on")  # fmt: skip
    add_command(grp, "unit-list", "list packed units",
                ("--status", {"choices": specs.PACK_STATUSES}), "--lot")  # fmt: skip
    add_command(grp, "unit-show", "show a packed unit with label checks", "code")
    add_command(grp, "label-check", "record a label verification scan",
                ("--code", _REQ), ("--unit", _REQ), ("--scanned-serial", _EMPTY),
                ("--result", {"choices": specs.LABEL_RESULTS}),
                ("--checked-by", _EMPTY), "--checked-on", ("--notes", _EMPTY))  # fmt: skip
    add_command(grp, "seal", "seal a packed unit", "code")
    add_command(grp, "dispatch", "dispatch a sealed unit", "code",
                ("--shipment", _REQ))  # fmt: skip
    add_command(grp, "report", "packaging and label report")
    return {_GROUP: _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.packaging_command](store, config, args)


def _label_check(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    check = packaging.check_label(
        store, config.actor, args.code, args.unit,
        scanned_serial=args.scanned_serial, result=args.result,
        checked_by=args.checked_by, checked_on=args.checked_on, notes=args.notes,
    )  # fmt: skip
    return check, 0 if check["result"] == "match" else 1


def _report(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    report = packaging.packaging_report(store)
    return report, 1 if report["label_mismatched"] else 0


_ACTIONS: dict[str, Action] = {
    "spec-add": lambda s, c, a: ok(
        packaging.create_pack_spec(
            s,
            c.actor,
            a.code,
            a.part,
            a.kind,
            a.units_per_pack,
            customer_code=a.customer,
            tare_g=parse_grams(a.tare_kg),
            max_gross_g=parse_grams(a.max_gross_kg),
            label_template=a.label_template,
        )
    ),
    "spec-list": lambda s, c, a: ok({"specs": packaging.list_pack_specs(s, a.part, a.status)}),
    "spec-status": lambda s, c, a: ok(packaging.set_pack_spec_status(s, c.actor, a.code, a.status)),
    "pack": lambda s, c, a: ok(
        packaging.pack_unit(
            s,
            c.actor,
            a.code,
            a.spec,
            a.quantity,
            a.label_serial,
            lot_code=a.lot,
            gross_g=parse_grams(a.gross_kg),
            packed_on=a.packed_on,
        )
    ),
    "unit-list": lambda s, c, a: ok({"units": packaging.list_packed_units(s, a.status, a.lot)}),
    "unit-show": lambda s, c, a: ok(packaging.get_packed_unit(s, a.code)),
    "label-check": _label_check,
    "seal": lambda s, c, a: ok(packaging.seal_unit(s, c.actor, a.code)),
    "dispatch": lambda s, c, a: ok(packaging.dispatch_unit(s, c.actor, a.code, a.shipment)),
    "report": _report,
}
