"""Heat-treatment qualification commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import heat_treatment, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_GROUP = "heat-treatment"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "heat-treatment qualification", "heat_treatment_command")
    add_command(grp, "qualify", "qualify a furnace for a cycle", ("--code", _REQ),
                ("--asset", _REQ),
                ("--cycle", {"required": True, "choices": specs.HT_CYCLE_TYPES}),
                ("--setpoint-c", {"type": int, "required": True}),
                ("--tolerance-c", {"type": int, "required": True}),
                ("--qualified-on", _REQ), ("--expires-on", _REQ))  # fmt: skip
    add_command(grp, "survey", "record a TUS or SAT survey", ("--code", _REQ),
                ("--qualification", _REQ),
                ("--kind", {"required": True, "choices": specs.HT_SURVEY_KINDS}),
                ("--measured-min-c", {"type": int, "required": True}),
                ("--measured-max-c", {"type": int, "required": True}),
                "--surveyed-on", ("--surveyor", _EMPTY))  # fmt: skip
    add_command(grp, "withdraw", "withdraw a qualification", "code")
    add_command(grp, "show", "show a qualification with surveys", "code")
    add_command(grp, "list", "list qualifications", "--asset",
                ("--status", {"choices": specs.HT_QUAL_STATUSES}))  # fmt: skip
    add_command(grp, "check", "check a furnace may run a cycle", ("--asset", _REQ),
                ("--cycle", {"required": True, "choices": specs.HT_CYCLE_TYPES}),
                "--as-of")  # fmt: skip
    add_command(grp, "report", "suspended, expiring and expired qualifications",
                "--as-of", ("--warn-days", {"type": int, "default": 30}))  # fmt: skip
    return {_GROUP: dispatcher(_ACTIONS, "heat_treatment_command")}


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = heat_treatment.qualification_report(s, a.as_of, a.warn_days)
    bad = report["suspended"] or report["expired"]
    return report, 1 if bad else 0


_ACTIONS: dict[str, Action] = {
    "qualify": lambda s, c, a: ok(
        heat_treatment.qualify(
            s,
            c.actor,
            a.code,
            a.asset,
            a.cycle,
            a.setpoint_c,
            a.tolerance_c,
            a.qualified_on,
            a.expires_on,
        )
    ),
    "survey": lambda s, c, a: ok(
        heat_treatment.record_survey(
            s,
            c.actor,
            a.code,
            a.qualification,
            a.kind,
            a.measured_min_c,
            a.measured_max_c,
            a.surveyed_on,
            a.surveyor,
        )
    ),
    "withdraw": lambda s, c, a: ok(heat_treatment.withdraw_qualification(s, c.actor, a.code)),
    "show": lambda s, c, a: ok(heat_treatment.get_qualification(s, a.code)),
    "list": lambda s, c, a: ok(
        {"qualifications": heat_treatment.list_qualifications(s, a.asset, a.status)}
    ),
    "check": lambda s, c, a: ok(heat_treatment.require_qualified(s, a.asset, a.cycle, a.as_of)),
    "report": _report,
}
