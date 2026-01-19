"""Skills coverage commands: skill bench depth and the
gap report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import skills_gap
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import Group, ok

group = Group("skills", "skills coverage analytics")


def _profiles(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"skills": skills_gap.skill_profiles(s, as_of=a.as_of or None)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = skills_gap.report(s, as_of=a.as_of or None)
    return payload, 1 if payload["gaps"] or payload["single_points"] else 0


group.add("profiles", "coverage profile per skill", ("--as-of", _EMPTY), action=_profiles)
group.add(
    "report",
    "gaps, single points and expiring certifications",
    ("--as-of", _EMPTY),
    action=_report,
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the skills command group."""
    return group.register(sub)
