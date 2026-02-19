"""Compressed air commands: compressors, header readings, the
leak register and the priced leak report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import air, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("air", "compressed air system")

group.add(
    "compressor-create",
    "register a compressor with its rated duty",
    ("--code", _REQ),
    ("--name", _REQ),
    ("--kind", {"required": True, "choices": specs.COMPRESSOR_KINDS}),
    ("--rated-kw-milli", _REQ_INT),
    ("--rated-flow-litres-min", _REQ_INT),
    ("--header-pressure-deci-kpa", _REQ_INT),
    ("--specific-power-milli", _REQ_INT),
    ("--energy-cents-per-kwh", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        air.create_compressor(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            a.rated_kw_milli,
            a.rated_flow_litres_min,
            a.header_pressure_deci_kpa,
            a.specific_power_milli,
            energy_cents_per_kwh=a.energy_cents_per_kwh,
            notes=a.notes,
        )
    ),
)
group.listing(
    "compressor-list",
    "list compressors",
    "compressors",
    air.list_compressors,
    ("--kind", {"choices": specs.COMPRESSOR_KINDS}),
    ("--status", {"choices": specs.COMPRESSOR_STATUSES}),
    filters=("kind", "status"),
)
group.showing("compressor-show", "show a compressor with readings and leaks", air.get_compressor)
group.status(
    "compressor-status",
    "move a compressor to a new status",
    air.set_compressor_status,
    specs.COMPRESSOR_STATUSES,
)
group.add(
    "reading-record",
    "record a header pressure and dew-point reading",
    ("--code", _REQ),
    ("--compressor", _REQ),
    ("--pressure-deci-kpa", _REQ_INT),
    ("--dew-point-milli-c", _REQ_INT),
    ("--read-on", _EMPTY),
    ("--flow-litres-min", {"type": int, "default": 0}),
    ("--energy-kwh-milli", {"type": int, "default": 0}),
    action=lambda s, c, a: ok(
        air.record_reading(
            s,
            c.actor,
            a.code,
            a.compressor,
            a.pressure_deci_kpa,
            a.dew_point_milli_c,
            read_on=a.read_on or None,
            flow_litres_min=a.flow_litres_min,
            energy_kwh_milli=a.energy_kwh_milli,
        )
    ),
)


def _leak_record(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    result = air.record_leak(
        s,
        c.actor,
        a.code,
        a.location,
        a.orifice_milli_mm,
        a.pressure_deci_kpa,
        compressor_code=a.compressor or None,
        found_on=a.found_on or None,
        notes=a.notes,
    )
    return result, 1 if result["severity"] in ("major", "critical") else 0


group.add(
    "leak-record",
    "register a leak; flow and severity derived",
    ("--code", _REQ),
    ("--location", _REQ),
    ("--orifice-milli-mm", _REQ_INT),
    ("--pressure-deci-kpa", _REQ_INT),
    ("--compressor", _EMPTY),
    ("--found-on", _EMPTY),
    ("--notes", _EMPTY),
    action=_leak_record,
)
group.listing(
    "leak-list",
    "list leaks by estimated flow",
    "leaks",
    air.list_leaks,
    ("--status", {"choices": specs.LEAK_STATUSES}),
    ("--severity", {"choices": specs.LEAK_SEVERITIES}),
    filters=("status", "severity"),
)
group.showing("leak-show", "show one leak", air.get_leak)
group.add(
    "leak-repair",
    "close a leak as repaired",
    "code",
    ("--repaired-on", _EMPTY),
    ("--repair-cost-cents", {"type": int, "default": 0}),
    action=lambda s, c, a: ok(
        air.repair_leak(s, c.actor, a.code, a.repaired_on or None, a.repair_cost_cents)
    ),
)
group.add(
    "report",
    "priced open-leak report",
    ("--year-hours", {"type": int, "default": 6000}),
    action=lambda s, c, a: ok(air.air_report(s, a.year_hours)),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the air command group."""
    return group.register(sub)
