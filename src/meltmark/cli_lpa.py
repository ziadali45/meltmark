"""Layered process audit commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common, lpa, specs
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_R = cli_common.REQUIRED
_E = cli_common.EMPTY_DEFAULT
_GROUP = "lpa"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "layered process audits", "lpa_command")
    add_command(
        grp, "check", "record a layered audit check",
        ("--code", _R),
        ("--layer", {"required": True, "choices": specs.LPA_LAYERS}),
        ("--area", {"required": True, "choices": specs.AUDIT_AREAS}),
        ("--auditor", _R), "--checked-on",
    )  # fmt: skip
    add_command(
        grp, "list", "list layered audit checks",
        ("--layer", {"choices": specs.LPA_LAYERS}),
        ("--area", {"choices": specs.AUDIT_AREAS}),
    )  # fmt: skip
    add_command(grp, "show", "show a check with items", "code")
    add_command(
        grp, "item", "judge one layered audit item",
        ("--code", _R), ("--check", _R), ("--question", _R),
        ("--result", {"required": True, "choices": specs.LPA_RESULTS}),
        ("--correction", _E),
    )  # fmt: skip
    add_command(grp, "report", "layered audit report", "--as-of")
    return {_GROUP: _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.lpa_command](store, config, args)


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = lpa.lpa_report(s, a.as_of)
    return report, 1 if report["layers_without_recent_check"] else 0


_ACTIONS: dict[str, Action] = {
    "check": lambda s, c, a: ok(
        lpa.record_check(
            s,
            c.actor,
            a.code,
            a.layer,
            a.area,
            a.auditor,
            checked_on=a.checked_on,
        )
    ),
    "list": lambda s, c, a: ok({"checks": lpa.list_checks(s, a.layer, a.area)}),
    "show": lambda s, c, a: ok(lpa.get_check(s, a.code)),
    "item": lambda s, c, a: ok(
        lpa.record_item(
            s,
            c.actor,
            a.code,
            a.check,
            a.question,
            a.result,
            correction=a.correction,
        )
    ),
    "report": _report,
}
