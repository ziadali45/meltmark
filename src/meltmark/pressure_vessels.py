"""Pressure vessels: wall loss is the clock that matters.

Thickness readings at the thinnest point give a corrosion
rate; the margin above the code minimum divided by that
rate is the remaining life, and half-life inspection rules
set the next examination. A vessel at or below minimum
thickness is condemned by arithmetic, not by opinion."""

from datetime import timedelta
from typing import Any

from meltmark import entities, specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, parse_date


def create_vessel(
    store: Store,
    actor: str | None,
    code: str,
    location: str,
    kind: str,
    design_pressure_kpa: int,
    nominal_thickness_milli_mm: int,
    minimum_thickness_milli_mm: int,
    commissioned_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Register one pressure vessel with its wall limits."""
    cleaned = clean_code(code, "vessel code")
    checked_kind = specs.check_member(kind, specs.VESSEL_KINDS, "vessel kind")
    if design_pressure_kpa <= 0:
        raise ValidationError("design pressure must be positive")
    if minimum_thickness_milli_mm <= 0:
        raise ValidationError("minimum thickness must be positive")
    if nominal_thickness_milli_mm <= minimum_thickness_milli_mm:
        raise ValidationError("nominal thickness must exceed the minimum")
    store.insert_audited(
        actor,
        "pressure_vessel",
        cleaned,
        f"location={location.strip()} kind={checked_kind} "
        f"design_pressure_kpa={design_pressure_kpa}",
        "pressure_vessels",
        {
            "code": cleaned,
            "location": clean_text(location, "location"),
            "kind": checked_kind,
            "design_pressure_kpa": design_pressure_kpa,
            "nominal_thickness_milli_mm": nominal_thickness_milli_mm,
            "minimum_thickness_milli_mm": minimum_thickness_milli_mm,
            "commissioned_on": date_or_today(commissioned_on, "commissioned date"),
            "status": "in_service",
            "notes": notes.strip(),
        },
        "pressure vessel",
    )
    return get_vessel(store, cleaned)


def corrosion_rate_milli_mm_year(
    nominal_milli_mm: int, latest_milli_mm: int, commissioned_on: str, measured_on: str
) -> int | None:
    """Wall loss since commissioning, per year. None when the
    reading predates commissioning or no time has passed."""
    days = (
        parse_date(measured_on, "measured date") - parse_date(commissioned_on, "commissioned date")
    ).days
    if days <= 0:
        return None
    loss = nominal_milli_mm - latest_milli_mm
    # Rounded to the nearest milli-mm so leap days do not
    # shave a whole unit off a decade-long rate.
    return (loss * 365 + days // 2) // days


def remaining_life_milli_years(
    latest_milli_mm: int, minimum_milli_mm: int, rate_milli_mm_year: int | None
) -> int | None:
    """Years of wall margin left at the measured rate; None
    when the rate is unknown or the wall is not thinning."""
    if rate_milli_mm_year is None or rate_milli_mm_year <= 0:
        return None
    margin = latest_milli_mm - minimum_milli_mm
    return margin * 1000 // rate_milli_mm_year


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "vessel_readings", "vessel_id", "readings", "measured_on, code")
    store.attach_children(
        rows, "vessel_examinations", "vessel_id", "examinations", "examined_on, code"
    )
    for row in rows:
        readings = row["readings"]
        thinnest = min((int(r["thickness_milli_mm"]) for r in readings), default=None)
        latest = readings[-1] if readings else None
        row["readings_count"] = len(readings)
        row["thinnest_milli_mm"] = thinnest
        row["latest_measured_on"] = latest["measured_on"] if latest else None
        rate = (
            corrosion_rate_milli_mm_year(
                int(row["nominal_thickness_milli_mm"]),
                int(thinnest),
                str(row["commissioned_on"]),
                str(latest["measured_on"]),
            )
            if thinnest is not None and latest is not None
            else None
        )
        row["corrosion_rate_milli_mm_year"] = rate
        life = (
            remaining_life_milli_years(int(thinnest), int(row["minimum_thickness_milli_mm"]), rate)
            if thinnest is not None
            else None
        )
        row["remaining_life_milli_years"] = life
        row["condemned"] = thinnest is not None and thinnest <= int(
            row["minimum_thickness_milli_mm"]
        )
        entities.summarise_children(
            row,
            "examinations",
            count_as="examinations_count",
            latest_fields={"latest_result": "result"},
            sum_fields={"examination_cost_cents": "cost_cents"},
            last_on=("last_examined_on", "examined_on"),
        )
    return rows


get_vessel = entities.code_getter("pressure_vessels", "pressure vessel", _decorate)
list_vessels = entities.status_lister(
    "pressure_vessels", specs.VESSEL_STATUSES, _decorate, order_by="location, code"
)

# In service, out of service, retired; retired is final.
set_vessel_status = transitions.status_setter(
    "pressure_vessel", "pressure_vessels", "pressure vessel", get_vessel,
    specs.VESSEL_STATUSES, final=("retired",),
    final_suffix="; status is final", action="pressure_vessel_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    vessel_code: str,
    thickness_milli_mm: int,
    point: str = "",
    measured_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one ultrasonic thickness reading."""
    if thickness_milli_mm <= 0:
        raise ValidationError("thickness must be positive")
    vessel = get_vessel(store, vessel_code)
    if vessel["status"] == "retired":
        raise ConflictError(f"pressure vessel {vessel['code']} is retired")
    store.insert_audited(
        actor,
        "vessel_reading",
        clean_code(code, "reading code"),
        f"vessel={vessel['code']} thickness_milli_mm={thickness_milli_mm}",
        "vessel_readings",
        {
            "code": clean_code(code, "reading code"),
            "vessel_id": vessel["id"],
            "point": point.strip(),
            "thickness_milli_mm": thickness_milli_mm,
            "measured_on": date_or_today(measured_on, "measured date"),
            "notes": notes.strip(),
        },
        "vessel reading",
    )
    return get_vessel(store, str(vessel["code"]))


def record_examination(
    store: Store,
    actor: str | None,
    code: str,
    vessel_code: str,
    examination_kind: str,
    result: str,
    cost_cents: int = 0,
    examined_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record a statutory examination and its result."""
    checked_kind = specs.check_member(examination_kind, specs.EXAMINATION_KINDS, "examination kind")
    checked_result = specs.check_member(result, specs.EXAMINATION_RESULTS, "examination result")
    if cost_cents < 0:
        raise ValidationError("examination cost must not be negative")
    vessel = get_vessel(store, vessel_code)
    if vessel["status"] == "retired":
        raise ConflictError(f"pressure vessel {vessel['code']} is retired")
    store.insert_audited(
        actor,
        "vessel_examination",
        clean_code(code, "examination code"),
        f"vessel={vessel['code']} kind={checked_kind} result={checked_result}",
        "vessel_examinations",
        {
            "code": clean_code(code, "examination code"),
            "vessel_id": vessel["id"],
            "examination_kind": checked_kind,
            "result": checked_result,
            "cost_cents": cost_cents,
            "examined_on": date_or_today(examined_on, "examined date"),
            "notes": notes.strip(),
        },
        "vessel examination",
    )
    return get_vessel(store, str(vessel["code"]))


def next_examination_due(vessel: dict[str, Any]) -> str:
    """Half the remaining life from the last examination,
    capped at five years and floored at six months; vessels
    with no measured rate run on the five-year cap."""
    anchor = vessel["last_examined_on"] or vessel["commissioned_on"]
    start = parse_date(str(anchor), "examination anchor")
    life = vessel["remaining_life_milli_years"]
    interval_days = 5 * 365 if life is None else min(5 * 365, max(182, int(life) * 365 // 2000))
    return (start + timedelta(days=interval_days)).isoformat()


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Condemned vessels, short remaining life, overdue
    examinations and the fastest corrosion rates."""
    day = as_of_date(as_of)
    vessels = [v for v in list_vessels(store) if v["status"] != "retired"]
    for vessel in vessels:
        vessel["next_examination_due_on"] = next_examination_due(vessel)
    short_life = [
        v["code"]
        for v in vessels
        if v["remaining_life_milli_years"] is not None
        and int(v["remaining_life_milli_years"]) < 5000
    ]
    fastest = sorted(
        (v for v in vessels if v["corrosion_rate_milli_mm_year"] is not None),
        key=lambda v: -int(v["corrosion_rate_milli_mm_year"]),
    )[:5]
    return {
        "as_of": day.isoformat(),
        "vessels": len(vessels),
        "condemned": [v["code"] for v in vessels if v["condemned"]],
        "short_remaining_life": short_life,
        "examination_overdue": [
            v["code"] for v in vessels if str(v["next_examination_due_on"]) < day.isoformat()
        ],
        "failed_examinations": [v["code"] for v in vessels if v["latest_result"] == "fail"],
        "never_measured": [v["code"] for v in vessels if v["readings_count"] == 0],
        "examination_cost_cents": sum(int(v["examination_cost_cents"]) for v in vessels),
        "fastest_corrosion": [
            {"code": v["code"], "rate_milli_mm_year": v["corrosion_rate_milli_mm_year"]}
            for v in fastest
        ],
    }
