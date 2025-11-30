"""Pressure vessels: wall loss is the clock that matters.

Thickness readings at the thinnest point give a corrosion
rate; the margin above the code minimum divided by that
rate is the remaining life, and half-life inspection rules
set the next examination. A vessel at or below minimum
thickness is condemned by arithmetic, not by opinion."""

from typing import Any

from meltmark import entities, specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, parse_date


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
    return loss * 365 // days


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
