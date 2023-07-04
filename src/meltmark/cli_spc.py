"""SPC commands: series, points, statistics, capability, imports."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common, spc, spc_import, spc_stats, spc_trend, specs
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_milli

_R = cli_common.REQUIRED
_E = cli_common.EMPTY_DEFAULT


def _milli(text: str | None) -> int | None:
    """Parse a decimal unit value into milli-units exactly."""
    if text is None:
        return None
    return parse_milli(text, "value")


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, "spc", "statistical process control", "spc_command")
    add_command(
        grp, "series-add", "declare a control-chart series",
        ("--code", _R), ("--name", _R),
        ("--kind", {"required": True, "choices": specs.SPC_KINDS}),
        ("--unit", _E), "--alloy", ("--part", _E),
        "--lsl", "--usl", "--target",
    )  # fmt: skip
    add_command(
        grp, "series-list", "list SPC series",
        ("--kind", {"choices": specs.SPC_KINDS}), "--alloy", "--part",
    )  # fmt: skip
    add_command(grp, "series-retire", "retire an SPC series", "code")
    add_command(
        grp, "point", "record one SPC point (value in series unit)",
        ("--code", _R), ("--series", _R), ("--value", _R),
        ("--at", {"required": True, "dest": "measured_at"}), ("--source", _E),
    )  # fmt: skip
    add_command(grp, "points", "list points in measured order", "code")
    add_command(grp, "stats", "mean, sigma and capability for a series", "code")
    add_command(grp, "chart", "control limits and rule violations", "code")
    add_command(
        grp, "capability", "capability report by alloy/part", "--alloy", "--part"
    )  # fmt: skip
    add_command(
        grp, "import-chemistry", "import spectrometer points", "code",
        ("--element", _R),
    )  # fmt: skip
    add_command(
        grp, "import-inspection", "import inspection points", "code", ("--check", _R)
    )  # fmt: skip
    add_command(
        grp, "drift", "series drift halves and slope", "code",
        ("--recent", {"type": int, "default": 5}),
    )  # fmt: skip
    add_command(
        grp, "drift-report", "drift by series, largest shift first",
        ("--kind", {"choices": specs.SPC_KINDS}),
    )  # fmt: skip
    return {"spc": _spc}


def _spc(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.spc_command](store, config, args)


def _chart(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    chart = spc_stats.control_chart(s, a.code)
    return chart, 0 if chart["in_control"] else 1


_ACTIONS: dict[str, Action] = {
    "series-add": lambda s, c, a: ok(
        spc.create_series(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            unit=a.unit,
            alloy_code=a.alloy,
            part_number=a.part,
            lsl_milli=_milli(a.lsl),
            usl_milli=_milli(a.usl),
            target_milli=_milli(a.target),
        )
    ),
    "series-list": lambda s, c, a: ok({"series": spc.list_series(s, a.kind, a.alloy, a.part)}),
    "series-retire": lambda s, c, a: ok(spc.retire_series(s, c.actor, a.code)),
    "point": lambda s, c, a: ok(
        spc_stats.record_point(
            s,
            c.actor,
            a.code,
            a.series,
            _milli(a.value) or 0,
            a.measured_at,
            source_ref=a.source,
        )
    ),
    "points": lambda s, c, a: ok({"points": spc_stats.list_points(s, a.code)}),
    "stats": lambda s, c, a: ok(spc_stats.series_statistics(s, a.code)),
    "chart": _chart,
    "capability": lambda s, c, a: ok(spc_stats.capability_report(s, a.alloy, a.part)),
    "import-chemistry": lambda s, c, a: ok(
        spc_import.import_chemistry_points(s, c.actor, a.code, a.element)
    ),
    "import-inspection": lambda s, c, a: ok(
        spc_import.import_inspection_points(s, c.actor, a.code, a.check)
    ),
    "drift": lambda s, c, a: ok(spc_trend.drift(s, a.code, a.recent)),
    "drift-report": lambda s, c, a: ok(spc_trend.drift_report(s, a.kind)),
}
