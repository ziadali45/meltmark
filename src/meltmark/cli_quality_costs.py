"""Cost-of-quality commands. Amounts are money on the command line,
exact cents in storage; periods are YYYY-MM."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import quality_costs, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_cents

_GROUP = "quality-cost"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "cost of quality", "quality_cost_command")
    add_command(grp, "record", "record a quality cost entry", ("--code", _REQ),
                ("--category", {"required": True, "choices": specs.COQ_CATEGORIES}),
                ("--amount", _REQ), ("--incurred-on", _REQ),
                ("--subcategory", {"choices": specs.COQ_SUBCATEGORIES, "default": "other"}),
                ("--customer", _EMPTY), ("--part", _EMPTY), ("--source-ref", _EMPTY),
                ("--notes", _EMPTY))  # fmt: skip
    add_command(grp, "list", "list quality cost entries", "--period",
                ("--category", {"choices": specs.COQ_CATEGORIES}), "--customer",
                ("--status", {"choices": specs.COQ_ENTRY_STATUSES}))  # fmt: skip
    add_command(grp, "show", "show one quality cost entry", "code")
    add_command(grp, "void", "void an entry with a reason", "code", ("--reason", _REQ))
    add_command(grp, "target-set", "set a monthly bucket target", ("--code", _REQ),
                ("--period", _REQ),
                ("--category", {"required": True, "choices": specs.COQ_CATEGORIES}),
                ("--target", _REQ))  # fmt: skip
    add_command(grp, "report", "monthly cost-of-quality report", ("--period", _REQ),
                "--sales")  # fmt: skip
    add_command(grp, "by-customer", "failure cost by customer", "--period")
    add_command(grp, "trend", "conformance against failure trend",
                ("--months", {"type": int, "default": 6}))  # fmt: skip
    return {_GROUP: dispatcher(_ACTIONS, "quality_cost_command")}


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    sales = parse_cents(a.sales) if a.sales else None
    report = quality_costs.period_report(s, a.period, sales_cents=sales)
    return report, 1 if report["over_target_buckets"] else 0


_ACTIONS: dict[str, Action] = {
    "record": lambda s, c, a: ok(
        quality_costs.record_entry(
            s,
            c.actor,
            a.code,
            a.category,
            parse_cents(a.amount),
            a.incurred_on,
            subcategory=a.subcategory,
            customer_code=a.customer,
            part_number=a.part,
            source_ref=a.source_ref,
            notes=a.notes,
        )
    ),
    "list": lambda s, c, a: ok(
        {"entries": quality_costs.list_entries(s, a.period, a.category, a.customer, a.status)}
    ),
    "show": lambda s, c, a: ok(quality_costs.get_entry(s, a.code)),
    "void": lambda s, c, a: ok(quality_costs.void_entry(s, c.actor, a.code, a.reason)),
    "target-set": lambda s, c, a: ok(
        quality_costs.set_target(s, c.actor, a.code, a.period, a.category, parse_cents(a.target))
    ),
    "report": _report,
    "by-customer": lambda s, c, a: ok(quality_costs.customer_report(s, a.period)),
    "trend": lambda s, c, a: ok(quality_costs.trend(s, a.months)),
}
