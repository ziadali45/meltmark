"""Cycle-count commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import count_adjust, count_schedules, count_trend, cycle_counts, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_GROUP = "count"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    gsub = group_subparsers(sub, _GROUP, "cycle counts and inventory accuracy", "count_command")
    add_command(gsub, "create", "schedule a count, snapshot expected", ("--code", _REQ),
                ("--kind", {"required": True, "choices": specs.COUNT_KINDS}),
                ("--scheduled-on", _REQ), ("--notes", _EMPTY))  # fmt: skip
    add_command(gsub, "show", "show a count session with lines", "code")
    add_command(gsub, "list", "list count sessions",
                ("--status", {"choices": specs.COUNT_SESSION_STATUSES}),
                ("--kind", {"choices": specs.COUNT_KINDS}))  # fmt: skip
    add_command(gsub, "record", "record a counted quantity", "code", ("--item", _REQ),
                ("--counted", {"required": True, "type": int}))  # fmt: skip
    add_command(gsub, "investigate", "record a variance finding", "code",
                ("--item", _REQ), ("--finding", _REQ))  # fmt: skip
    add_command(gsub, "adjust", "apply variance with second-actor approval", "code",
                ("--item", _REQ), ("--approver", _REQ))  # fmt: skip
    add_command(gsub, "accept", "accept variance without adjusting", "code",
                ("--item", _REQ), ("--approver", _REQ))  # fmt: skip
    add_command(gsub, "close", "close a fully resolved session", "code")
    add_command(gsub, "accuracy", "inventory accuracy report",
                ("--kind", {"choices": specs.COUNT_KINDS}))  # fmt: skip
    add_command(gsub, "schedule-create", "create a recurring count schedule", ("--code", _REQ),
                ("--kind", {"required": True, "choices": specs.COUNT_KINDS}),
                ("--interval-days", {"required": True, "type": int}),
                ("--first-due-on", _REQ), ("--notes", _EMPTY))  # fmt: skip
    add_command(gsub, "schedule-list", "list count schedules",
                ("--status", {"choices": ("active", "paused")}))  # fmt: skip
    add_command(gsub, "schedule-due", "schedules due by a date", "--as-of")
    add_command(gsub, "schedule-run", "run a schedule, creating its session", "code",
                ("--session-code", _REQ), ("--run-on", _REQ))  # fmt: skip
    add_command(gsub, "schedule-status", "pause or resume a schedule", "code",
                ("--status", {"required": True, "choices": ("active", "paused")}))  # fmt: skip
    add_command(gsub, "trend", "accuracy by closed session",
                ("--kind", {"choices": specs.COUNT_KINDS}))  # fmt: skip
    add_command(gsub, "offenders", "items varying in repeat sessions",
                ("--min-sessions", {"type": int, "default": 2}))  # fmt: skip
    add_command(gsub, "shrinkage", "net variance direction by item kind")
    return {_GROUP: _count}


def _count(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.count_command](store, config, args)


def _offenders(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    found = count_trend.repeat_offenders(store, args.min_sessions)
    return found, 1 if found["offender_count"] else 0


_ACTIONS: dict[str, Action] = {
    "create": lambda s, c, a: ok(
        cycle_counts.create_session(s, c.actor, a.code, a.kind, a.scheduled_on, notes=a.notes)
    ),
    "show": lambda s, c, a: ok(cycle_counts.get_session(s, a.code)),
    "list": lambda s, c, a: ok({"sessions": cycle_counts.list_sessions(s, a.status, a.kind)}),
    "record": lambda s, c, a: ok(count_adjust.record_count(s, c.actor, a.code, a.item, a.counted)),
    "investigate": lambda s, c, a: ok(
        count_adjust.investigate(s, c.actor, a.code, a.item, a.finding)
    ),
    "adjust": lambda s, c, a: ok(count_adjust.adjust_line(s, c.actor, a.code, a.item, a.approver)),
    "accept": lambda s, c, a: ok(count_adjust.accept_line(s, c.actor, a.code, a.item, a.approver)),
    "close": lambda s, c, a: ok(count_adjust.close_session(s, c.actor, a.code)),
    "accuracy": lambda s, c, a: ok(count_adjust.accuracy_report(s, a.kind)),
    "schedule-create": lambda s, c, a: ok(
        count_schedules.create_schedule(
            s, c.actor, a.code, a.kind, a.interval_days, a.first_due_on, notes=a.notes
        )
    ),
    "schedule-list": lambda s, c, a: ok({"schedules": count_schedules.list_schedules(s, a.status)}),
    "schedule-due": lambda s, c, a: ok({"schedules": count_schedules.due_schedules(s, a.as_of)}),
    "schedule-run": lambda s, c, a: ok(
        count_schedules.run_schedule(s, c.actor, a.code, a.session_code, a.run_on)
    ),
    "schedule-status": lambda s, c, a: ok(
        count_schedules.set_schedule_status(s, c.actor, a.code, a.status)
    ),
    "trend": lambda s, c, a: ok(count_trend.session_series(s, a.kind)),
    "offenders": _offenders,
    "shrinkage": lambda s, c, a: ok(count_trend.shrinkage(s)),
}
