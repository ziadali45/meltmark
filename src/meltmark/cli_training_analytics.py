"""Training analytics commands: course profiles and the
expiry report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import training_analytics
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import Group, ok

group = Group("training-analytics", "training expiry analytics")


def _courses(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"courses": training_analytics.course_profiles(s, as_of=a.as_of or None)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = training_analytics.report(s, as_of=a.as_of or None)
    return payload, 1 if payload["expired"] else 0


group.add("courses", "pass rate and expiries per course", ("--as-of", _EMPTY), action=_courses)
group.add(
    "report",
    "pass rate, expired and expiring certifications",
    ("--as-of", _EMPTY),
    action=_report,
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the training-analytics command group."""
    return group.register(sub)
