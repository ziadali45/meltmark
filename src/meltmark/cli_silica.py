"""Silica exposure commands: open samples, record timed readings,
report the TWA verdict, and summarise exposure by area."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import silica, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("silica", "respirable silica exposure")

group.calling(
    "create",
    "open a silica exposure sample",
    silica.create_sample,
    ("--code", _REQ),
    ("--area", _REQ),
    ("--task", {"required": True, "choices": specs.SILICA_TASKS}),
    ("--worker", _REQ),
    ("--sampled-on", _EMPTY),
    ("--shift-minutes", {"type": int, "default": 480}),
    ("--limit-ug-m3", {"type": int, "default": 50}),
    ("--notes", _EMPTY),
    fields=("code", "area", "task", "worker"),
    kwargs=("shift_minutes", "limit_ug_m3", "notes"),
    optional=("sampled_on",),
)
group.add(
    "list",
    "list silica samples",
    ("--area", _EMPTY),
    ("--task", {"choices": specs.SILICA_TASKS}),
    ("--status", {"choices": specs.SILICA_STATUSES}),
    action=lambda s, c, a: ok(
        {"samples": silica.list_samples(s, a.area or None, a.task, a.status)}
    ),
)
group.showing("show", "show a sample with its readings", silica.get_sample)
group.calling(
    "reading",
    "record a timed concentration reading",
    silica.record_reading,
    ("--code", _REQ),
    ("--sample", _REQ),
    ("--period-minutes", _REQ_INT),
    ("--concentration-ug-m3", _REQ_INT),
    ("--location", _EMPTY),
    fields=("code", "sample", "period_minutes", "concentration_ug_m3", "location"),
)


def _report_sample(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    result = silica.report_sample(s, c.actor, a.code)
    return result, 1 if result["verdict"] == "over_limit" else 0


group.add(
    "report-sample",
    "report a sample; exit 1 over the limit",
    "code",
    action=_report_sample,
)
group.add(
    "report",
    "silica exposure report by area",
    action=lambda s, c, a: ok(silica.silica_report(s)),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the silica command group."""
    return group.register(sub)
