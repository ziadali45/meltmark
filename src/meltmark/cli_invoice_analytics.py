"""Invoice analytics commands: customer and status
profiles, overdue exposure, and the collection report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import invoice_analytics
from meltmark.cli_common import Group, ok

group = Group("invoice-analytics", "invoice collection analytics")


def _customers(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"customers": invoice_analytics.customer_profiles(s)})


def _statuses(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"statuses": invoice_analytics.status_profiles(s)})


def _overdue(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    rows = invoice_analytics.overdue(s, as_of=a.as_of)
    return {"overdue": rows}, 1 if rows else 0


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = invoice_analytics.report(s, as_of=a.as_of)
    return payload, 1 if payload["overdue"] else 0


group.add("customers", "billed and outstanding per customer", action=_customers)
group.add("statuses", "billed value per invoice status", action=_statuses)
group.add("overdue", "invoices past due with money outstanding", "--as-of", action=_overdue)
group.add("report", "billing and collection report", "--as-of", action=_report)

register = group.register
