"""Lifting-sling commands: register, lift planning,
examinations and the report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import slings, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("slings", "lifting slings")

group.add(
    "create",
    "register a lifting sling",
    ("--code", _REQ),
    ("--kind", {"required": True, "choices": specs.SLING_KINDS}),
    ("--rated-kg", _REQ_INT),
    ("--legs", {"type": int, "default": 1}),
    ("--exam-interval-days", {"type": int, "default": 180}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        slings.create_sling(
            s,
            c.actor,
            a.code,
            a.kind,
            a.rated_kg,
            legs=a.legs,
            exam_interval_days=a.exam_interval_days,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    ),
)
group.listing(
    "list",
    "list slings, optionally by status",
    "slings",
    slings.list_slings,
    ("--status", {"choices": specs.SLING_STATUSES}),
    filters=("status",),
)
group.showing("show", "show one sling with examinations", slings.get_sling)


def _plan(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = slings.plan_lift(s, a.code, a.load_kg, angle_degrees=a.angle_degrees)
    return payload, 0 if payload["approved"] else 1


group.add(
    "plan",
    "judge a planned lift against derated capacity",
    "code",
    ("--load-kg", _REQ_INT),
    ("--angle-degrees", {"type": int, "default": 60}),
    action=_plan,
)


def _exam(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = slings.record_exam(
        s,
        c.actor,
        a.code,
        a.sling,
        a.result,
        examined_on=a.examined_on or None,
        notes=a.notes,
    )
    return payload, 1 if a.result == "fail" else 0


group.add(
    "exam",
    "record a thorough examination",
    ("--code", _REQ),
    ("--sling", _REQ),
    ("--result", {"required": True, "choices": specs.SLING_RESULTS}),
    ("--examined-on", _EMPTY),
    ("--notes", _EMPTY),
    action=_exam,
)
group.reporting("report", "census, exam-due and quarantined slings", slings.report, "exam_due")


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the slings command group."""
    return group.register(sub)
