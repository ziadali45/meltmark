"""System commands: init, reports, audit, export/import, backup."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from meltmark import (
    audit,
    backup,
    exporting,
    health,
    heat_yield,
    metrics,
    production_reports,
    reports,
    scrap_costs,
    traceability,
    transfer,
    wip_ageing,
)
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    sub.add_parser("init", help="create the database if needed and report its state")
    sub.add_parser("health", help="integrity, foreign keys, schema and file mode check")
    sub.add_parser("metrics", help="Prometheus text exposition of recorded foundry state")

    report_sub = group_subparsers(sub, "report", "aggregation reports", "report_command")
    report_sub.add_parser("summary", help="counts, open order value, yield by alloy, furnace use")
    yield_parser = report_sub.add_parser(
        "yield-scrap", help="good vs scrap by alloy for lots shaken out in a period"
    )
    yield_parser.add_argument("--since", help="ISO timestamp with offset, inclusive")
    yield_parser.add_argument("--until", help="ISO timestamp with offset, exclusive")
    report_sub.add_parser("wip", help="lots and castings waiting at each route step")
    report_sub.add_parser(
        "utilisation", help="furnace, ladle and treatment-unit use and lining wear"
    )
    trace_parser = report_sub.add_parser(
        "trace", help="order -> heat -> mold -> lot -> inspection chain"
    )
    trace_parser.add_argument("--heat")
    trace_parser.add_argument("--lot")
    trace_parser.add_argument("--order")
    report_sub.add_parser("traceability", help="lot traceability completeness and gaps")
    report_sub.add_parser("heat-yield", help="metal yield per heat, worst named")
    scrap_parser = report_sub.add_parser(
        "scrap-cost", help="scrap material, energy and labour cost by reason, alloy or period"
    )
    scrap_parser.add_argument("--rate-card", required=True)
    scrap_parser.add_argument("--group-by", choices=("reason", "alloy", "period"), default="reason")
    scrap_parser.add_argument("--since", help="ISO timestamp with offset, inclusive")
    scrap_parser.add_argument("--until", help="ISO timestamp with offset, exclusive")
    rework_parser = report_sub.add_parser(
        "rework-cost", help="rework attempts, minutes and labour cost by step"
    )
    rework_parser.add_argument("--rate-card", required=True)
    rework_parser.add_argument("--since", help="ISO timestamp with offset, inclusive")
    rework_parser.add_argument("--until", help="ISO timestamp with offset, exclusive")
    report_sub.add_parser("first-pass-yield", help="monthly first-pass yield trend")
    ageing_parser = report_sub.add_parser(
        "wip-ageing", help="in-route lots bucketed by days since shakeout"
    )
    ageing_parser.add_argument("--as-of")
    audit_sub = group_subparsers(sub, "audit", "audit trail", "audit_command")
    alist = audit_sub.add_parser("list", help="list audit entries, newest first")
    alist.add_argument("--entity")
    alist.add_argument("--code", dest="entity_code")
    alist.add_argument("--actor-filter", dest="actor_filter")
    alist.add_argument("--limit", type=int, default=100)

    export = sub.add_parser("export", help="export a JSON bundle")
    export.add_argument("--out", help="write to this file instead of stdout")
    imp = sub.add_parser("import", help="import a JSON bundle (partial import exits 1)")
    imp.add_argument("path")
    bak = sub.add_parser("backup", help="back up the database to a new file")
    bak.add_argument("path")
    res = sub.add_parser("restore", help="restore a backup onto the --db path (must not exist)")
    res.add_argument("path")

    return {
        "init": _init,
        "health": _health,
        "metrics": lambda store, config, args: ok(metrics.exposition(store)),
        "report": _report,
        "audit": _audit,
        "export": _export,
        "import": _import,
        "backup": _backup,
    }


def _init(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    row = store.one("SELECT MAX(version) AS v FROM schema_migrations")
    return ok({"db": str(config.db_path), "schema_version": row["v"] if row else None})


def _health(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return health.check(store, config.db_path)


def _report(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.report_command == "yield-scrap":
        return ok(production_reports.yield_scrap(store, since=args.since, until=args.until))
    if args.report_command == "wip":
        return ok(production_reports.wip_by_step(store))
    if args.report_command == "utilisation":
        return ok(production_reports.utilisation(store))
    if args.report_command == "trace":
        return ok(
            traceability.trace(store, heat_code=args.heat, lot_code=args.lot, order_code=args.order)
        )
    if args.report_command == "traceability":
        result = traceability.completeness_report(store)
        return result, 1 if result["lots_without_heat"] else 0
    if args.report_command == "heat-yield":
        result = heat_yield.heat_yield(store)
        return result, 1 if result["below_floor"] else 0
    if args.report_command == "scrap-cost":
        return ok(
            scrap_costs.scrap_cost_report(
                store, args.rate_card, since=args.since, until=args.until, group_by=args.group_by
            )
        )
    if args.report_command == "rework-cost":
        return ok(
            scrap_costs.rework_report(store, args.rate_card, since=args.since, until=args.until)
        )
    if args.report_command == "first-pass-yield":
        return ok(scrap_costs.first_pass_yield(store))
    if args.report_command == "wip-ageing":
        return ok(wip_ageing.wip_ageing(store, as_of=args.as_of))
    return ok(reports.summary(store))


def _audit(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    rows = audit.list_audit(store, args.entity, args.entity_code, args.actor_filter, args.limit)
    return ok({"audit": rows})


def _export(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    bundle = exporting.export_bundle(store)
    if args.out:
        Path(args.out).write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n")
        return ok({"path": args.out, "alloys": len(bundle["alloys"])})
    return ok(bundle)


def _import(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    try:
        bundle = json.loads(Path(args.path).read_text())
    except OSError as exc:
        raise ValidationError(f"cannot read import file {args.path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValidationError(f"import file is not valid JSON: {exc}") from exc
    result = transfer.import_bundle(store, config.actor, bundle)
    return result, 1 if result["partial"] else 0


def _backup(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return ok(backup.backup(store, Path(args.path)))
