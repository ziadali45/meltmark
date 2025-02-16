"""Gating design commands: draft, trial, approve, report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import gating, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "draft a gating design",
        ("--code", _REQ),
        ("--part", _REQ),
        ("--system", {"required": True, "choices": specs.GATING_SYSTEMS}),
        ("--sprue-area-mm2", {"type": int, "required": True}),
        ("--runner-area-mm2", {"type": int, "required": True}),
        ("--ingate-area-mm2", {"type": int, "required": True}),
        ("--casting-g", {"type": int, "required": True}),
        ("--gating-g", {"type": int, "required": True}),
        ("--revision", {"default": "A"}),
        ("--pour-time-s", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list gating designs",
        ("--part", _EMPTY),
        ("--status", {"choices": specs.GATING_DESIGN_STATUSES}),
    ),
    ("show", "show a design with trials", "code"),
    ("approved", "show the approved design for a part", "part"),
    (
        "trial",
        "record a trial pour",
        ("--code", _REQ),
        ("--design", _REQ),
        ("--molds-poured", {"type": int, "required": True}),
        ("--molds-good", {"type": int, "required": True}),
        ("--poured-on", _EMPTY),
        ("--heat", _EMPTY),
        ("--misruns", {"type": int, "default": 0}),
    ),
    (
        "approve",
        "approve a design with a passed trial",
        "code",
        ("--approved-by", _REQ),
        "--approved-on",
    ),
    ("report", "gating yield and trial report"),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        gating.create_design(
            s,
            c.actor,
            a.code,
            a.part,
            a.system,
            a.sprue_area_mm2,
            a.runner_area_mm2,
            a.ingate_area_mm2,
            a.casting_g,
            a.gating_g,
            revision=a.revision,
            pour_time_s=a.pour_time_s,
            notes=a.notes,
        )
    )


def _trial(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = gating.record_trial(
        s,
        c.actor,
        a.code,
        a.design,
        a.molds_poured,
        a.molds_good,
        poured_on=a.poured_on or None,
        heat_code=a.heat or None,
        misruns=a.misruns,
    )
    verdict = next(t["verdict"] for t in result["trials"] if t["code"] == a.code)
    return result, 0 if verdict == "pass" else 1


def _approved(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    design = gating.approved_design(s, a.part)
    return {"part_number": a.part, "approved": design}, 0 if design else 1


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"designs": gating.list_designs(s, a.part or None, a.status)}),
    "show": lambda s, c, a: ok(gating.get_design(s, a.code)),
    "approved": _approved,
    "trial": _trial,
    "approve": lambda s, c, a: ok(
        gating.approve_design(s, c.actor, a.code, a.approved_by, a.approved_on)
    ),
    "report": lambda s, c, a: ok(gating.gating_report(s)),
}

register = group_register("gating", "gating system designs", "gating_command", _COMMANDS, _ACTIONS)
