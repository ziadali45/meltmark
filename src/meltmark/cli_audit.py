"""Data-quality audit commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import data_quality, shop_health, shop_reports
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    gsub = group_subparsers(sub, "quality", "cross-entity data-quality audit", "quality_command")
    run = gsub.add_parser("run", help="run consistency checks; exit 1 on errors")
    run.add_argument("--severity", choices=("error", "warning", "info"))
    run.add_argument("--as-of", help="date for overdue checks (default today)")
    gsub.add_parser("checks", help="list the checks the audit runs")
    gsub.add_parser("shop-summary", help="tooling, core, and campaign summary")
    gsub.add_parser("tooling", help="tooling utilisation and remaining life")
    gsub.add_parser("core-yield", help="core production yield by part")
    gsub.add_parser("core-defects", help="core defect pareto by reason")
    gsub.add_parser("campaigns", help="campaign health and heats remaining")
    health = gsub.add_parser("health", help="dated decision roll-up across shop signals")
    health.add_argument("--as-of", required=True)
    return {"quality": _audit}


def _audit(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    reports = {
        "shop-summary": shop_reports.shop_summary,
        "tooling": shop_reports.tooling_utilisation,
        "core-yield": shop_reports.core_yield,
        "core-defects": shop_reports.core_defect_pareto,
        "campaigns": shop_reports.campaign_health,
    }
    if args.quality_command in reports:
        return ok(reports[args.quality_command](store))
    if args.quality_command == "checks":
        return ok({"checks": data_quality.check_names()})
    if args.quality_command == "health":
        result = shop_health.health(store, args.as_of)
        return result, 1 if result["signal_total"] else 0
    result = data_quality.audit(store, severity=args.severity, as_of=args.as_of)
    return result, 1 if result["by_severity"].get("error") else 0
