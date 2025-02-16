"""Mechanical test batch commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common as cc
from meltmark import mechanical, specs
from meltmark.cli_common import Actions, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_R = cc.REQUIRED
_E = cc.EMPTY_DEFAULT
_GROUP = "mechanical"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "mechanical test batches", "mechanical_command")
    add_command(
        grp, "create", "open a mechanical test batch",
        ("--code", _R), ("--tested-on", _E), ("--heat", _E), ("--part", _E),
        ("--alloy", _E), ("--standard", _E), ("--lab", _E), ("--notes", _E),
    )  # fmt: skip
    add_command(
        grp, "list", "list mechanical test batches", "--heat",
        ("--status", {"choices": specs.MECH_BATCH_STATUSES}),
    )  # fmt: skip
    add_command(grp, "show", "show a batch with specimens", "code")
    add_command(
        grp, "specimen", "record one specimen",
        ("--code", _R), ("--batch", _R),
        ("--kind", {"required": True, "choices": specs.MECH_TEST_KINDS}),
        ("--source", {"required": True, "choices": specs.SPECIMEN_SOURCES}),
        ("--tensile-mpa", {"type": int}), ("--yield-mpa", {"type": int}),
        ("--elongation-bp", {"type": int}), ("--hardness-hb", {"type": int}),
        ("--impact-j", {"type": int}),
        ("--min-tensile-mpa", {"type": int, "default": 0}),
        ("--min-yield-mpa", {"type": int, "default": 0}),
        ("--min-elongation-bp", {"type": int, "default": 0}),
    )  # fmt: skip
    add_command(grp, "complete", "complete a batch", "code", "--completed-on")
    add_command(grp, "report", "mechanical pass-rate report")
    return {_GROUP: dispatcher(_ACTIONS, "mechanical_command")}


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        mechanical.create_batch(
            s,
            c.actor,
            a.code,
            tested_on=a.tested_on or None,
            heat_code=a.heat or None,
            part_number=a.part,
            alloy_code=a.alloy,
            standard=a.standard,
            lab=a.lab,
            notes=a.notes,
        )
    )


def _specimen(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        mechanical.record_specimen(
            s,
            c.actor,
            a.code,
            a.batch,
            a.kind,
            a.source,
            tensile_mpa=a.tensile_mpa,
            yield_mpa=a.yield_mpa,
            elongation_bp=a.elongation_bp,
            hardness_hb=a.hardness_hb,
            impact_j=a.impact_j,
            min_tensile_mpa=a.min_tensile_mpa,
            min_yield_mpa=a.min_yield_mpa,
            min_elongation_bp=a.min_elongation_bp,
        )
    )


def _complete(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = mechanical.complete_batch(s, c.actor, a.code, a.completed_on)
    return result, 1 if result["result"] == "fail" else 0


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = mechanical.mechanical_report(s)
    return report, 1 if report["failed"] else 0


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"batches": mechanical.list_batches(s, a.heat, a.status)}),
    "show": lambda s, c, a: ok(mechanical.get_batch(s, a.code)),
    "specimen": _specimen,
    "complete": _complete,
    "report": _report,
}
