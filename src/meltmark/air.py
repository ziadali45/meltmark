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
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive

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


def annual_leak_cost_cents(
    flow_litres_min_milli: int,
    specific_power_milli_kw_per_m3_min: int,
    energy_cents_per_kwh: int,
    year_hours: int = _DEFAULT_YEAR_HOURS,
) -> int:
    """Annual energy cost of one leak: flow in m3/min times
    specific power gives kW, times operating hours and price."""
    flow_m3_min_milli = flow_litres_min_milli // 1000
    kw_milli = flow_m3_min_milli * specific_power_milli_kw_per_m3_min // 1000
    kwh_milli = kw_milli * year_hours
    return kwh_milli * energy_cents_per_kwh // 1000


def record_leak(
    store: Store,
    actor: str | None,
    code: str,
    location: str,
    orifice_milli_mm: int,
    pressure_deci_kpa: int,
    compressor_code: str | None = None,
    found_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Register one leak; flow and severity are derived from the
    orifice and header pressure, never stated by hand."""
    cleaned = clean_code(code, "leak code")
    require_positive(orifice_milli_mm, "orifice milli-mm")
    require_positive(pressure_deci_kpa, "pressure deci-kPa")
    flow = estimate_leak_flow(orifice_milli_mm, pressure_deci_kpa)
    severity = leak_severity(flow)
    day = date_or_today(found_on, "found on")
    with store.audited(actor, "air_leak", "air_leak", cleaned) as entry:
        compressor_id = get_compressor(store, compressor_code)["id"] if compressor_code else None
        entry.code = cleaned
        entry.detail = f"location={location.strip()} flow_milli={flow} severity={severity}"
        store.insert_audited_row(
            entry,
            "air_leaks",
            {
                "code": cleaned,
                "compressor_id": compressor_id,
                "location": clean_text(location, "leak location"),
                "orifice_milli_mm": orifice_milli_mm,
                "pressure_deci_kpa": pressure_deci_kpa,
                "flow_litres_min_milli": flow,
                "severity": severity,
                "status": "open",
                "found_on": day,
                "repaired_on": None,
                "repair_cost_cents": 0,
                "notes": notes.strip(),
            },
            "air leak",
            cleaned,
        )
    return get_leak(store, cleaned)


def get_leak(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT l.*, c.code AS compressor_code FROM air_leaks l "
        "LEFT JOIN compressors c ON c.id = l.compressor_id WHERE l.code = ?",
        code,
        "air leak",
        "leak code",
    )
    return row


def list_leaks(store: Store, status: str | None = None, severity: str | None = None) -> Rows:
    return store.filtered(
        "SELECT l.*, c.code AS compressor_code FROM air_leaks l "
        "LEFT JOIN compressors c ON c.id = l.compressor_id",
        [
            specs.member_filter("l.status = ?", status, specs.LEAK_STATUSES, "status"),
            specs.member_filter("l.severity = ?", severity, specs.LEAK_SEVERITIES, "severity"),
        ],
        "l.flow_litres_min_milli DESC, l.code",
    )


def repair_leak(
    store: Store,
    actor: str | None,
    code: str,
    repaired_on: str | None = None,
    repair_cost_cents: int = 0,
) -> dict[str, Any]:
    """Close one leak as repaired with its repair cost, so payback
    against the priced annual loss stays on record."""
    if repair_cost_cents < 0:
        raise ValidationError("repair cost must not be negative")
    day = date_or_today(repaired_on, "repaired on")
    with store.audited(actor, "air_leak_repair", "air_leak", code) as entry:
        leak = get_leak(store, code)
        entry.code = leak["code"]
        if leak["status"] == "repaired":
            raise ConflictError(f"leak {leak['code']} is already repaired")
        if day < str(leak["found_on"]):
            raise ValidationError(f"repaired on {day} is before found on {leak['found_on']}")
        entry.detail = f"repair_cost_cents={repair_cost_cents}"
        store.conn.execute(
            "UPDATE air_leaks SET status = 'repaired', repaired_on = ?, "
            "repair_cost_cents = ? WHERE id = ?",
            (day, repair_cost_cents, leak["id"]),
        )
    return get_leak(store, code)


def set_compressor_status(
    store: Store, actor: str | None, code: str, status: str
) -> dict[str, Any]:
    """Move a compressor between running, standby, maintenance and
    retired. A retired compressor is terminal."""
    chosen = specs.check_member(status, specs.COMPRESSOR_STATUSES, "status")
    with store.audited(actor, "compressor_status", "compressor", code) as entry:
        compressor = get_compressor(store, code)
        entry.code = compressor["code"]
        if compressor["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"compressor {compressor['code']} is retired; status is final")
        entry.detail = f"status {compressor['status']} -> {chosen}"
        store.conn.execute(
            "UPDATE compressors SET status = ? WHERE id = ?", (chosen, compressor["id"])
        )
    return get_compressor(store, code)


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    compressor_code: str,
    pressure_deci_kpa: int,
    dew_point_milli_c: int,
    read_on: str | None = None,
    flow_litres_min: int = 0,
    energy_kwh_milli: int = 0,
) -> dict[str, Any]:
    """Record one header reading: pressure, pressure dew point,
    delivered flow and metered energy for the period."""
    cleaned = clean_code(code, "air reading code")
    require_positive(pressure_deci_kpa, "pressure deci-kPa")
    if flow_litres_min < 0 or energy_kwh_milli < 0:
        raise ValidationError("flow and energy must not be negative")
    day = date_or_today(read_on, "read on")
    with store.audited(actor, "air_reading", "compressor", compressor_code) as entry:
        compressor = get_compressor(store, compressor_code)
        entry.code = compressor["code"]
        if compressor["status"] == "retired":
            raise ConflictError(f"compressor {compressor['code']} is retired; readings closed")
        entry.detail = (
            f"reading={cleaned} pressure_deci_kpa={pressure_deci_kpa} "
            f"dew_point_milli_c={dew_point_milli_c}"
        )
        store.insert_audited_row(
            entry,
            "air_readings",
            {
                "code": cleaned,
                "compressor_id": compressor["id"],
                "read_on": day,
                "pressure_deci_kpa": pressure_deci_kpa,
                "dew_point_milli_c": dew_point_milli_c,
                "flow_litres_min": flow_litres_min,
                "energy_kwh_milli": energy_kwh_milli,
            },
            "air reading",
            cleaned,
        )
    return get_compressor(store, compressor_code)


def air_report(store: Store, year_hours: int = _DEFAULT_YEAR_HOURS) -> dict[str, Any]:
    """Open leaks priced by annual energy loss, worst first, with
    the repair payback for each priced leak and fleet totals."""
    require_positive(year_hours, "year hours")
    compressors = {row["code"]: row for row in list_compressors(store)}
    priced: list[dict[str, Any]] = []
    unpriced = 0
    for leak in list_leaks(store):
        if leak["status"] not in ("open", "scheduled"):
            continue
        compressor = compressors.get(str(leak["compressor_code"]))
        if compressor is None or not int(compressor["energy_cents_per_kwh"]):
            unpriced += 1
            continue
        annual = annual_leak_cost_cents(
            int(leak["flow_litres_min_milli"]),
            int(compressor["specific_power_milli_kw_per_m3_min"]),
            int(compressor["energy_cents_per_kwh"]),
            year_hours,
        )
        priced.append(
            {
                "code": leak["code"],
                "location": leak["location"],
                "severity": leak["severity"],
                "flow_litres_min_milli": leak["flow_litres_min_milli"],
                "annual_cost_cents": annual,
            }
        )
    priced.sort(key=lambda row: -int(row["annual_cost_cents"]))
    return {
        "year_hours": year_hours,
        "compressors": len(compressors),
        "running": sum(1 for row in compressors.values() if row["status"] == "running"),
        "open_leaks_priced": priced,
        "open_leaks_unpriced": unpriced,
        "annual_leak_cost_cents": sum(int(row["annual_cost_cents"]) for row in priced),
        "open_leak_flow_litres_min_milli": sum(int(row["flow_litres_min_milli"]) for row in priced),
    }
