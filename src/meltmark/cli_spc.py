"""SPC commands: series, points, statistics, capability, imports."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import spc, spc_import, spc_stats, spc_trend, specs
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_milli


def _milli(text: str | None) -> int | None:
    """Parse a decimal unit value into milli-units exactly."""
    if text is None:
        return None
    return parse_milli(text, "value")


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    gsub = group_subparsers(sub, "spc", "statistical process control", "spc_command")
    series = gsub.add_parser("series-add", help="declare a control-chart series")
    series.add_argument("--code", required=True)
    series.add_argument("--name", required=True)
    series.add_argument("--kind", required=True, choices=specs.SPC_KINDS)
    series.add_argument("--unit", default="")
    series.add_argument("--alloy")
    series.add_argument("--part", default="")
    series.add_argument("--lsl")
    series.add_argument("--usl")
    series.add_argument("--target")
    listing = gsub.add_parser("series-list", help="list SPC series")
    listing.add_argument("--kind", choices=specs.SPC_KINDS)
    listing.add_argument("--alloy")
    listing.add_argument("--part")
    gsub.add_parser("series-retire", help="retire an SPC series").add_argument("code")
    point = gsub.add_parser("point", help="record one SPC point (value in series unit)")
    point.add_argument("--code", required=True)
    point.add_argument("--series", required=True)
    point.add_argument("--value", required=True)
    point.add_argument("--at", required=True, dest="measured_at")
    point.add_argument("--source", default="")
    gsub.add_parser("points", help="list points in measured order").add_argument("code")
    gsub.add_parser("stats", help="mean, sigma and capability for a series").add_argument("code")
    gsub.add_parser("chart", help="control limits and rule violations").add_argument("code")
    capability = gsub.add_parser("capability", help="capability report by alloy/part")
    capability.add_argument("--alloy")
    capability.add_argument("--part")
    chemistry = gsub.add_parser("import-chemistry", help="import spectrometer points")
    chemistry.add_argument("code")
    chemistry.add_argument("--element", required=True)
    inspection = gsub.add_parser("import-inspection", help="import inspection points")
    inspection.add_argument("code")
    inspection.add_argument("--check", required=True)
    drift = gsub.add_parser("drift", help="series drift halves and slope")
    drift.add_argument("code")
    drift.add_argument("--recent", type=int, default=5)
    report = gsub.add_parser("drift-report", help="drift by series, largest shift first")
    report.add_argument("--kind", choices=specs.SPC_KINDS)
    return {"spc": _spc}


def _spc(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.spc_command
    if command == "series-add":
        return ok(
            spc.create_series(
                store,
                config.actor,
                args.code,
                args.name,
                args.kind,
                unit=args.unit,
                alloy_code=args.alloy,
                part_number=args.part,
                lsl_milli=_milli(args.lsl),
                usl_milli=_milli(args.usl),
                target_milli=_milli(args.target),
            )
        )
    if command == "series-list":
        return ok({"series": spc.list_series(store, args.kind, args.alloy, args.part)})
    if command == "series-retire":
        return ok(spc.retire_series(store, config.actor, args.code))
    if command == "point":
        value = _milli(args.value)
        return ok(
            spc_stats.record_point(
                store,
                config.actor,
                args.code,
                args.series,
                value or 0,
                args.measured_at,
                source_ref=args.source,
            )
        )
    if command == "points":
        return ok({"points": spc_stats.list_points(store, args.code)})
    if command == "stats":
        return ok(spc_stats.series_statistics(store, args.code))
    if command == "chart":
        chart = spc_stats.control_chart(store, args.code)
        return chart, 0 if chart["in_control"] else 1
    if command == "capability":
        return ok(spc_stats.capability_report(store, args.alloy, args.part))
    if command == "import-chemistry":
        return ok(spc_import.import_chemistry_points(store, config.actor, args.code, args.element))
    if command == "import-inspection":
        return ok(spc_import.import_inspection_points(store, config.actor, args.code, args.check))
    if command == "drift":
        return ok(spc_trend.drift(store, args.code, args.recent))
    return ok(spc_trend.drift_report(store, args.kind))
