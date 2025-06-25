"""Compressed air commands: compressors, header readings, the
leak register and the priced leak report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import air, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_AIR_COMMANDS: tuple[Command, ...] = (
    (
        "compressor-create",
        "register a compressor with its rated duty",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"required": True, "choices": specs.COMPRESSOR_KINDS}),
        ("--rated-kw-milli", {"required": True, "type": int}),
        ("--rated-flow-litres-min", {"required": True, "type": int}),
        ("--header-pressure-deci-kpa", {"required": True, "type": int}),
        ("--specific-power-milli", {"required": True, "type": int}),
        ("--energy-cents-per-kwh", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "compressor-list",
        "list compressors",
        ("--kind", {"choices": specs.COMPRESSOR_KINDS}),
        ("--status", {"choices": specs.COMPRESSOR_STATUSES}),
    ),
    ("compressor-show", "show a compressor with readings and leaks", "code"),
    (
        "compressor-status",
        "move a compressor to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.COMPRESSOR_STATUSES}),
    ),
    (
        "reading-record",
        "record a header pressure and dew-point reading",
        ("--code", _REQ),
        ("--compressor", _REQ),
        ("--pressure-deci-kpa", {"required": True, "type": int}),
        ("--dew-point-milli-c", {"required": True, "type": int}),
        ("--read-on", _EMPTY),
        ("--flow-litres-min", {"type": int, "default": 0}),
        ("--energy-kwh-milli", {"type": int, "default": 0}),
    ),
    (
        "leak-record",
        "register a leak; flow and severity derived",
        ("--code", _REQ),
        ("--location", _REQ),
        ("--orifice-milli-mm", {"required": True, "type": int}),
        ("--pressure-deci-kpa", {"required": True, "type": int}),
        ("--compressor", _EMPTY),
        ("--found-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "leak-list",
        "list leaks by estimated flow",
        ("--status", {"choices": specs.LEAK_STATUSES}),
        ("--severity", {"choices": specs.LEAK_SEVERITIES}),
    ),
    ("leak-show", "show one leak", "code"),
    (
        "leak-repair",
        "close a leak as repaired",
        "code",
        ("--repaired-on", _EMPTY),
        ("--repair-cost-cents", {"type": int, "default": 0}),
    ),
    ("report", "priced open-leak report", ("--year-hours", {"type": int, "default": 6000})),
)


def _compressor_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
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
    )


def _reading_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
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
    )


def _leak_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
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


_AIR_ACTIONS: Actions = {
    "compressor-create": _compressor_create,
    "compressor-list": lambda s, c, a: ok(
        {"compressors": air.list_compressors(s, a.kind, a.status)}
    ),
    "compressor-show": lambda s, c, a: ok(air.get_compressor(s, a.code)),
    "compressor-status": lambda s, c, a: ok(
        air.set_compressor_status(s, c.actor, a.code, a.status)
    ),
    "reading-record": _reading_record,
    "leak-record": _leak_record,
    "leak-list": lambda s, c, a: ok({"leaks": air.list_leaks(s, a.status, a.severity)}),
    "leak-show": lambda s, c, a: ok(air.get_leak(s, a.code)),
    "leak-repair": lambda s, c, a: ok(
        air.repair_leak(s, c.actor, a.code, a.repaired_on or None, a.repair_cost_cents)
    ),
    "report": lambda s, c, a: ok(air.air_report(s, a.year_hours)),
}

register = group_register(
    "air", "compressed air system", "air_command", _AIR_COMMANDS, _AIR_ACTIONS
)
