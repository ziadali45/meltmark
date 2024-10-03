"""Non-destructive testing commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common as cc
from meltmark import ndt, specs
from meltmark.cli_common import Actions, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_R = cc.REQUIRED
_E = cc.EMPTY_DEFAULT
_GROUP = "ndt"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "non-destructive testing", "ndt_command")
    add_command(
        grp, "create", "open an ndt examination",
        ("--code", _R), ("--part", _R),
        ("--method", {"required": True, "choices": specs.NDT_METHODS}),
        ("--quantity", {"type": int, "required": True}),
        ("--lot", _E), ("--standard", _E), ("--inspector", _E),
        ("--examined-on", _E), ("--notes", _E),
    )  # fmt: skip
    add_command(
        grp, "list", "list ndt examinations", "--part",
        ("--method", {"choices": specs.NDT_METHODS}),
        ("--status", {"choices": specs.NDT_STATUSES}),
    )  # fmt: skip
    add_command(grp, "show", "show an examination with indications", "code")
    add_command(
        grp, "indication", "record one indication",
        ("--code", _R), ("--examination", _R),
        ("--kind", {"required": True, "choices": specs.INDICATION_KINDS}),
        ("--disposition", {"required": True, "choices": specs.INDICATION_DISPOSITIONS}),
        ("--size-milli-mm", {"type": int, "default": 0}), ("--location", _E),
    )  # fmt: skip
    add_command(grp, "complete", "complete an examination", "code", "--completed-on")
    add_command(grp, "cancel", "cancel an open examination", "code", ("--reason", _R))
    add_command(grp, "report", "ndt reject-rate report")
    return {_GROUP: dispatcher(_ACTIONS, "ndt_command")}


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        ndt.create_examination(
            s,
            c.actor,
            a.code,
            a.part,
            a.method,
            a.quantity,
            lot_code=a.lot or None,
            standard=a.standard,
            inspector=a.inspector,
            examined_on=a.examined_on or None,
            notes=a.notes,
        )
    )


def _complete(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = ndt.complete_examination(s, c.actor, a.code, a.completed_on)
    return result, 1 if result["result"] == "reject" else 0


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = ndt.ndt_report(s)
    return report, 1 if report["rejected"] else 0


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok(
        {"examinations": ndt.list_examinations(s, a.part, a.method, a.status)}
    ),
    "show": lambda s, c, a: ok(ndt.get_examination(s, a.code)),
    "indication": lambda s, c, a: ok(
        ndt.add_indication(
            s,
            c.actor,
            a.code,
            a.examination,
            a.kind,
            a.disposition,
            size_milli_mm=a.size_milli_mm,
            location=a.location,
        )
    ),
    "complete": _complete,
    "cancel": lambda s, c, a: ok(ndt.cancel_examination(s, c.actor, a.code, a.reason)),
    "report": _report,
}
