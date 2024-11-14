"""Vibration surveys: velocity readings at machine measurement
points, zoned against thresholds recorded on the survey.

Velocity is stated in milli-mm/s so zone boundaries stay exact.
A reading below the B threshold is zone A, below C is B, below D
is C, and at or above D is D. Closing a survey records its worst
reading zone; an empty survey cannot close."""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def zone_for(velocity_milli: int, survey: dict[str, Any]) -> str:
    """Zone a velocity against one survey's recorded thresholds."""
    if velocity_milli < int(survey["zone_b_milli"]):
        return "A"
    if velocity_milli < int(survey["zone_c_milli"]):
        return "B"
    if velocity_milli < int(survey["zone_d_milli"]):
        return "C"
    return "D"


def create_survey(
    store: Store,
    actor: str | None,
    code: str,
    machine_code: str,
    zone_b_milli: int,
    zone_c_milli: int,
    zone_d_milli: int,
    surveyed_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Open a vibration survey with its zone thresholds."""
    cleaned = clean_code(code, "survey code")
    machine = clean_text(machine_code, "machine code")
    for value, label in (
        (zone_b_milli, "zone B threshold"),
        (zone_c_milli, "zone C threshold"),
        (zone_d_milli, "zone D threshold"),
    ):
        require_positive(value, label)
    if not zone_b_milli < zone_c_milli < zone_d_milli:
        raise ValidationError("zone thresholds must increase B < C < D")
    day = date_or_today(surveyed_on, "surveyed on")
    with store.audited(actor, "create", "vibration_survey", cleaned) as entry:
        entry.detail = f"machine={machine}"
        store.insert_unique(
            "INSERT INTO vibration_surveys (code, machine_code, surveyed_on, "
            "zone_b_milli, zone_c_milli, zone_d_milli, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                machine,
                day,
                zone_b_milli,
                zone_c_milli,
                zone_d_milli,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "vibration survey",
            cleaned,
        )
    return get_survey(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "vibration_readings", "survey_id", "readings", "point, axis")
    for row in rows:
        readings = row["readings"]
        row["reading_count"] = len(readings)
        row["max_velocity_milli"] = (
            max(int(r["velocity_milli"]) for r in readings) if readings else None
        )
        row["zone_counts"] = {
            zone: sum(1 for r in readings if r["zone"] == zone) for zone in specs.VIBRATION_ZONES
        }
    return rows


def get_survey(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM vibration_surveys WHERE code = ?",
        code,
        "vibration survey",
        "survey code",
    )
    return _decorate(store, [row])[0]


def list_surveys(store: Store, machine_code: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM vibration_surveys",
        [
            ("machine_code = ?", machine_code.strip() if machine_code else None),
            specs.member_filter("status = ?", status, specs.SURVEY_STATUSES, "status"),
        ],
        "surveyed_on DESC, code",
    )
    return _decorate(store, rows)
