"""Vibration surveys: velocity readings at machine measurement
points, zoned against thresholds recorded on the survey.

Velocity is stated in milli-mm/s so zone boundaries stay exact.
A reading below the B threshold is zone A, below C is B, below D
is C, and at or above D is D. Closing a survey records its worst
reading zone; an empty survey cannot close."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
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


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    survey_code: str,
    point: str,
    axis: str,
    velocity_milli: int,
) -> dict[str, Any]:
    """Record one velocity reading, zoned at record time against the
    survey thresholds so later threshold changes cannot rewrite it."""
    cleaned = clean_code(code, "reading code")
    location = clean_text(point, "measurement point")
    chosen_axis = specs.check_member(axis, specs.MEASUREMENT_AXES, "axis")
    if velocity_milli < 0:
        raise ValidationError(f"velocity must not be negative, got {velocity_milli}")
    with store.audited(actor, "record_reading", "vibration_survey", survey_code) as entry:
        survey = get_survey(store, survey_code)
        entry.code = survey["code"]
        if survey["status"] != "open":
            raise ConflictError(f"survey {survey['code']} is closed; readings are closed")
        zone = zone_for(velocity_milli, survey)
        entry.detail = f"point={location} axis={chosen_axis} zone={zone}"
        store.insert_unique(
            "INSERT INTO vibration_readings (code, survey_id, point, axis, "
            "velocity_milli, zone, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                survey["id"],
                location,
                chosen_axis,
                velocity_milli,
                zone,
                entry.actor,
                utc_now(),
            ),
            "vibration reading",
            cleaned,
        )
    return get_survey(store, survey_code)


def close_survey(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Close an open survey, recording its worst reading zone."""
    with store.audited(actor, "close", "vibration_survey", code) as entry:
        survey = get_survey(store, code)
        entry.code = survey["code"]
        if survey["status"] != "open":
            raise ConflictError(f"survey {survey['code']} is already closed")
        if not survey["readings"]:
            raise ConflictError(f"survey {survey['code']} has no readings to close on")
        worst = max(
            (str(r["zone"]) for r in survey["readings"]),
            key=specs.VIBRATION_ZONES.index,
        )
        entry.detail = f"worst_zone={worst} readings={len(survey['readings'])}"
        store.conn.execute(
            "UPDATE vibration_surveys SET status = 'closed', worst_zone = ? WHERE id = ?",
            (worst, survey["id"]),
        )
    return get_survey(store, code)


def machine_trend(store: Store, machine_code: str) -> dict[str, Any]:
    """Closed surveys for one machine in date order with the change
    in worst zone since the previous closed survey."""
    surveys = [survey for survey in list_surveys(store, machine_code=machine_code, status="closed")]
    surveys.sort(key=lambda s: (str(s["surveyed_on"]), str(s["code"])))
    history = [
        {
            "code": s["code"],
            "surveyed_on": s["surveyed_on"],
            "worst_zone": s["worst_zone"],
            "max_velocity_milli": s["max_velocity_milli"],
        }
        for s in surveys
    ]
    change = None
    if len(history) >= 2:
        change = specs.VIBRATION_ZONES.index(str(history[-1]["worst_zone"])) - (
            specs.VIBRATION_ZONES.index(str(history[-2]["worst_zone"]))
        )
    return {"machine_code": machine_code.strip(), "surveys": history, "zone_change": change}


def vibration_report(store: Store) -> dict[str, Any]:
    """Closed surveys by worst zone and machines in zone C or D."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS surveys, SUM(status = 'closed') AS closed, "
        "SUM(worst_zone IN ('C', 'D')) AS alarming FROM vibration_surveys"
    )
    alarming = store.rows(
        "SELECT machine_code, code, surveyed_on, worst_zone FROM vibration_surveys "
        "WHERE status = 'closed' AND worst_zone IN ('C', 'D') "
        "ORDER BY worst_zone DESC, surveyed_on DESC"
    )
    return {
        "surveys": int(totals["surveys"]),
        "closed": int(totals["closed"] or 0),
        "alarming": int(totals["alarming"] or 0),
        "alarming_surveys": alarming,
    }
