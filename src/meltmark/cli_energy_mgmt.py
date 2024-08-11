"""Energy-management commands: monthly budgets, variance alerts,
intensity targets and periodic reviews. Energy is kWh on the command
line, milli-kWh in storage."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import energy_management, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_kwh

_COMMANDS: tuple[Command, ...] = (
    (
        "budget-set",
        "set a monthly asset energy budget",
        ("--code", _REQ),
        ("--asset-kind", {"required": True, "choices": specs.ASSET_KINDS}),
        ("--asset", _REQ),
        ("--period", _REQ),
        ("--budget-kwh", _REQ),
        "--target-kwh-per-tonne",
    ),
    ("budget-list", "list energy budgets", "--period", "--asset"),
    ("variance", "budget variance and alerts", ("--period", _REQ)),
    ("intensity", "asset intensity against target", ("--period", _REQ)),
    ("trend", "kWh per tonne trend", ("--months", {"type": int, "default": 6})),
    (
        "review-open",
        "open a periodic energy review",
        ("--code", _REQ),
        ("--period", _REQ),
        ("--reviewer", _REQ),
        "--reviewed-on",
        ("--summary", _EMPTY),
    ),
    ("review-show", "show a review with actions", "code"),
    (
        "action-add",
        "add a review action",
        ("--code", _REQ),
        ("--review", _REQ),
        ("--title", _REQ),
        ("--owner", _EMPTY),
        "--due-on",
        "--saving-kwh",
    ),
    (
        "action-close",
        "close a review action",
        "code",
        ("--outcome", {"required": True, "choices": ("done", "waived")}),
        ("--evidence", _REQ),
    ),
    ("review-close", "close a review with no open actions", "code"),
    ("report", "energy management report", ("--period", _REQ), "--as-of"),
)


def _variance(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = energy_management.budget_variance(s, a.period)
    return report, 1 if report["alerts"] or report["unbudgeted"] else 0


def _energy_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = energy_management.energy_report(s, a.period, a.as_of)
    flagged = bool(report["variance"]["alerts"] or report["overdue_actions"])
    return report, 1 if flagged else 0


_ACTIONS: Actions = {
    "budget-set": lambda s, c, a: ok(
        energy_management.set_budget(
            s,
            c.actor,
            a.code,
            a.asset_kind,
            a.asset,
            a.period,
            parse_kwh(a.budget_kwh),
            target_milli_kwh_per_tonne=(
                parse_kwh(a.target_kwh_per_tonne) if a.target_kwh_per_tonne else None
            ),
        )
    ),
    "budget-list": lambda s, c, a: ok(
        {"budgets": energy_management.list_budgets(s, a.period, a.asset)}
    ),
    "variance": _variance,
    "intensity": lambda s, c, a: ok(energy_management.asset_intensity(s, a.period)),
    "trend": lambda s, c, a: ok(energy_management.intensity_trend(s, a.months)),
    "review-open": lambda s, c, a: ok(
        energy_management.open_review(
            s, c.actor, a.code, a.period, a.reviewer, a.reviewed_on, a.summary
        )
    ),
    "review-show": lambda s, c, a: ok(energy_management.get_review(s, a.code)),
    "action-add": lambda s, c, a: ok(
        energy_management.add_action(
            s,
            c.actor,
            a.code,
            a.review,
            a.title,
            owner=a.owner,
            due_on=a.due_on,
            saving_milli_kwh=parse_kwh(a.saving_kwh) if a.saving_kwh else None,
        )
    ),
    "action-close": lambda s, c, a: ok(
        energy_management.close_action(s, c.actor, a.code, a.outcome, a.evidence)
    ),
    "review-close": lambda s, c, a: ok(energy_management.close_review(s, c.actor, a.code)),
    "report": _energy_report,
}

register = group_register(
    "energy-mgmt", "energy budgets and reviews", "energy_mgmt_command", _COMMANDS, _ACTIONS
)
