"""OEE commands: shift records, downtime events and the OEE report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import oee, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, SubParsers, add_command, dispatcher, group_subparsers, ok
from meltmark.cli_common import Handlers as _OeeHandlers
from meltmark.config import Config
from meltmark.store import Store

_GROUP = "oee"


def register(
    sub: SubParsers,
) -> _OeeHandlers:
    """Register OEE and downtime commands."""
    grp = group_subparsers(sub, _GROUP, "OEE and downtime", "oee_command")
    add_command(grp, "shift-record", "record a shift for OEE", ("--code", _REQ),
                ("--asset", _REQ), ("--shift-on", _REQ),
                ("--planned-minutes", {"type": int, "required": True}),
                ("--ideal-cycle-seconds", {"type": int, "required": True}),
                ("--total", {"type": int, "default": 0}),
                ("--good", {"type": int, "default": 0}))  # fmt: skip
    add_command(grp, "downtime-record", "record a downtime event", ("--code", _REQ),
                ("--asset", _REQ),
                ("--category", {"required": True, "choices": specs.DOWNTIME_CATEGORIES}),
                ("--reason", {"required": True, "choices": specs.DOWNTIME_REASONS}),
                ("--started-at", _REQ), "--ended-at",
                ("--minutes", {"type": int, "default": 0}),
                ("--note", _EMPTY))  # fmt: skip
    add_command(grp, "downtime-close", "close an open downtime event", "code", "--ended-at")
    add_command(grp, "shift-show", "show OEE for one shift", "code")
    add_command(grp, "shift-list", "list shifts with OEE", "--asset")
    add_command(grp, "pareto", "downtime pareto by reason", "--asset")
    add_command(grp, "report", "OEE report with open downtime", "--asset")
    return {_GROUP: dispatcher(_ACTIONS, "oee_command")}


def _oee_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = oee.oee_report(s, a.asset)
    return report, 1 if report["open_downtime"] else 0


_ACTIONS: Actions = {
    "shift-record": lambda s, c, a: ok(
        oee.record_shift(
            s,
            c.actor,
            a.code,
            a.asset,
            a.shift_on,
            a.planned_minutes,
            a.ideal_cycle_seconds,
            a.total,
            a.good,
        )
    ),
    "downtime-record": lambda s, c, a: ok(
        oee.record_downtime(
            s,
            c.actor,
            a.code,
            a.asset,
            a.category,
            a.reason,
            a.started_at,
            a.ended_at,
            a.minutes,
            a.note,
        )
    ),
    "downtime-close": lambda s, c, a: ok(oee.close_downtime(s, c.actor, a.code, a.ended_at)),
    "shift-show": lambda s, c, a: ok(oee.shift_oee(s, a.code)),
    "shift-list": lambda s, c, a: ok({"shifts": oee.list_shifts(s, a.asset)}),
    "pareto": lambda s, c, a: ok({"pareto": oee.downtime_pareto(s, a.asset)}),
    "report": _oee_report,
}
