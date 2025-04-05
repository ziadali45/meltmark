"""Compressed air: compressors, header readings and the leak
register for the foundry air system.

A leak's flow is estimated from its equivalent orifice diameter
and header pressure with the square-root rule: flow scales with
orifice area and with the square root of absolute pressure over
the reference pressure. Severity bands follow estimated flow.
Annual energy cost derives from the serving compressor's specific
power and energy price over a stated operating-hours year, so
repair priority and payback are priced from recorded figures."""

import math
from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive

# Reference: a 1 mm orifice at 700 kPa gauge passes about
# 65 litres/min of free air. Flow scales with area (diameter
# squared) and sqrt(absolute pressure / reference absolute).
_REFERENCE_FLOW_LITRES_MIN = 65.0
_REFERENCE_PRESSURE_DECI_KPA = 7000
_ATMOSPHERIC_DECI_KPA = 1013
_DEFAULT_YEAR_HOURS = 6000


def estimate_leak_flow(orifice_milli_mm: int, pressure_deci_kpa: int) -> int:
    """Estimated leak flow in milli-litres/min from orifice size
    and gauge header pressure."""
    diameter_mm = orifice_milli_mm / 1000
    absolute = pressure_deci_kpa + _ATMOSPHERIC_DECI_KPA
    reference_absolute = _REFERENCE_PRESSURE_DECI_KPA + _ATMOSPHERIC_DECI_KPA
    flow = _REFERENCE_FLOW_LITRES_MIN * diameter_mm**2 * math.sqrt(absolute / reference_absolute)
    return round(flow * 1000)


def leak_severity(flow_litres_min_milli: int) -> str:
    """Severity band from estimated flow: under 20 litres/min is
    minor, 20-100 moderate, 100-400 major, above that critical."""
    if flow_litres_min_milli < 20_000:
        return "minor"
    if flow_litres_min_milli < 100_000:
        return "moderate"
    if flow_litres_min_milli < 400_000:
        return "major"
    return "critical"


def create_compressor(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    rated_kw_milli: int,
    rated_flow_litres_min: int,
    header_pressure_deci_kpa: int,
    specific_power_milli_kw_per_m3_min: int,
    energy_cents_per_kwh: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one compressor with its rated duty and the specific
    power that prices every leak it feeds."""
    cleaned = clean_code(code, "compressor code")
    chosen = specs.check_member(kind, specs.COMPRESSOR_KINDS, "compressor kind")
    require_positive(rated_kw_milli, "rated kW milli")
    require_positive(rated_flow_litres_min, "rated flow")
    require_positive(header_pressure_deci_kpa, "header pressure")
    require_positive(specific_power_milli_kw_per_m3_min, "specific power")
    if energy_cents_per_kwh < 0:
        raise ValidationError("energy price must not be negative")
    store.insert_audited(
        actor,
        "compressor",
        cleaned,
        f"kind={chosen} rated_kw_milli={rated_kw_milli}",
        "compressors",
        {
            "code": cleaned,
            "name": clean_text(name, "compressor name"),
            "kind": chosen,
            "rated_kw_milli": rated_kw_milli,
            "rated_flow_litres_min": rated_flow_litres_min,
            "header_pressure_deci_kpa": header_pressure_deci_kpa,
            "specific_power_milli_kw_per_m3_min": specific_power_milli_kw_per_m3_min,
            "energy_cents_per_kwh": energy_cents_per_kwh,
            "running_hours_milli": 0,
            "status": "standby",
            "notes": notes.strip(),
        },
        "compressor",
    )
    return get_compressor(store, cleaned)


def _decorate_compressor(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "air_readings", "compressor_id", "readings", "read_on, code")
    store.attach_children(rows, "air_leaks", "compressor_id", "leaks", "found_on, code")
    for row in rows:
        open_leaks = [leak for leak in row["leaks"] if leak["status"] in ("open", "scheduled")]
        row["open_leak_count"] = len(open_leaks)
        row["open_leak_flow_litres_min_milli"] = sum(
            int(leak["flow_litres_min_milli"]) for leak in open_leaks
        )
        row["reading_count"] = len(row["readings"])
        row["latest_reading"] = row["readings"][-1] if row["readings"] else None
    return rows


def get_compressor(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM compressors WHERE code = ?", code, "compressor", "compressor code"
    )
    return _decorate_compressor(store, [row])[0]


def list_compressors(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM compressors",
        [
            specs.member_filter("kind = ?", kind, specs.COMPRESSOR_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.COMPRESSOR_STATUSES, "status"),
        ],
        "code",
    )
    return _decorate_compressor(store, rows)
