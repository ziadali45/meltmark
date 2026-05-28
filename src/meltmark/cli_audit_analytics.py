"""Audit analytics commands: actor, entity and action
profiles over the audit trail, plus the concentration
report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import audit_analytics
from meltmark.cli_common import Group, ok

group = Group("audit-analytics", "audit trail analytics")


def _actors(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"actors": audit_analytics.actor_profiles(s)})


def _entities(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"entities": audit_analytics.entity_profiles(s)})


def _actions(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"actions": audit_analytics.action_profiles(s)})


def _daily(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"daily": audit_analytics.daily_counts(s)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = audit_analytics.report(s)
    return payload, 1 if payload["concentrated_actors"] else 0


group.add("actors", "audit entries per actor", action=_actors)
group.add("entities", "audit entries per entity kind", action=_entities)
group.add("actions", "audit entries per action", action=_actions)
group.add("daily", "audit entries per day", action=_daily)
group.add("report", "audit concentration report", action=_report)

register = group.register
