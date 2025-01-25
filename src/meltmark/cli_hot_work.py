"""Hot-work permit commands: issue, record checks, start, close
with the fire watch, and report stale open permits."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import hot_work, specs
from meltmark.cli_common import EMPTY_DEFAULT, REQUIRED, Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_PERMIT_COMMANDS: tuple[Command, ...] = (
    (
        "issue",
        "issue a hot-work permit",
        ("--code", REQUIRED),
        ("--area", REQUIRED),
        ("--work-kind", {"required": True, "choices": specs.HOT_WORK_KINDS}),
        ("--valid-minutes", {"type": int, "default": 480}),
        ("--location", EMPTY_DEFAULT),
        ("--fire-watch", EMPTY_DEFAULT),
        ("--valid-on", EMPTY_DEFAULT),
        ("--notes", EMPTY_DEFAULT),
    ),
    (
        "list",
        "list hot-work permits",
        ("--area", EMPTY_DEFAULT),
        ("--status", {"choices": specs.HOT_WORK_STATUSES}),
    ),
    ("show", "show a permit with its checks", "code"),
    (
        "check",
        "record one required check",
        ("--code", REQUIRED),
        ("--permit", REQUIRED),
        ("--check-kind", {"required": True, "choices": specs.HOT_WORK_CHECKS}),
        ("--result", {"required": True, "choices": specs.HOT_WORK_CHECK_RESULTS}),
        ("--checked-by", REQUIRED),
    ),
    ("start", "start work once checks pass", "code", ("--started-at", REQUIRED)),
    (
        "close",
        "close a permit after the fire watch",
        "code",
        ("--work-ended-at", REQUIRED),
        ("--watch-ended-at", REQUIRED),
    ),
    ("report", "hot-work report with stale permits", ("--as-of", EMPTY_DEFAULT)),
)


def _issue(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        hot_work.issue_permit(
            s,
            c.actor,
            a.code,
            a.area,
            a.work_kind,
            valid_minutes=a.valid_minutes,
            location=a.location,
            fire_watch=a.fire_watch,
            valid_on=a.valid_on or None,
            notes=a.notes,
        )
    )


_PERMIT_ACTIONS: Actions = {
    "issue": _issue,
    "list": lambda s, c, a: ok({"permits": hot_work.list_permits(s, a.area or None, a.status)}),
    "show": lambda s, c, a: ok(hot_work.get_permit(s, a.code)),
    "check": lambda s, c, a: ok(
        hot_work.record_check(s, c.actor, a.code, a.permit, a.check_kind, a.result, a.checked_by)
    ),
    "start": lambda s, c, a: ok(hot_work.start_work(s, c.actor, a.code, a.started_at)),
    "close": lambda s, c, a: ok(
        hot_work.close_permit(s, c.actor, a.code, a.work_ended_at, a.watch_ended_at)
    ),
    "report": lambda s, c, a: ok(hot_work.hot_work_report(s, a.as_of or None)),
}

register = group_register(
    "hot-work", "hot-work permits", "hot_work_command", _PERMIT_COMMANDS, _PERMIT_ACTIONS
)
