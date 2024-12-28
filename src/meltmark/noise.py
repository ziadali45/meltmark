"""Noise dosimetry: a personal survey for one worker and task,
built from timed sound-level readings.

Dose accumulates against the criterion level recorded on the
survey: every exchange-rate step above the criterion halves the
allowed minutes, so dose is the sum over readings of sampled
minutes divided by allowed minutes at that level. The 8-hour TWA
is the level that would give the same dose over 480 minutes."""

import math
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today


def create_survey(
    store: Store,
    actor: str | None,
    code: str,
    area: str,
    task: str,
    worker: str,
    surveyed_on: str | None = None,
    shift_minutes: int = 480,
    criterion_db: int = 85,
    exchange_db: int = 3,
    notes: str = "",
) -> dict[str, Any]:
    """Open a noise survey for one worker performing one task."""
    cleaned = clean_code(code, "survey code")
    place = clean_text(area, "survey area")
    chosen_task = specs.check_member(task, specs.NOISE_TASKS, "task")
    person = clean_text(worker, "worker")
    if not 1 <= shift_minutes <= 960:
        raise ValidationError(f"shift must be 1..960 minutes, got {shift_minutes}")
    if not 40 <= criterion_db <= 120:
        raise ValidationError(f"criterion must be 40..120 dB, got {criterion_db}")
    if exchange_db not in (3, 5):
        raise ValidationError(f"exchange rate must be 3 or 5 dB, got {exchange_db}")
    day = date_or_today(surveyed_on, "surveyed on")
    store.insert_audited(
        actor,
        "noise_survey",
        cleaned,
        f"area={place} task={chosen_task} worker={person}",
        "noise_surveys",
        {
            "code": cleaned,
            "area": place,
            "task": chosen_task,
            "worker": person,
            "surveyed_on": day,
            "shift_minutes": shift_minutes,
            "criterion_db": criterion_db,
            "exchange_db": exchange_db,
            "notes": notes.strip(),
        },
        "noise survey",
    )
    return get_survey(store, cleaned)


def _dose_fraction(row: dict[str, Any]) -> float:
    criterion = int(row["criterion_db"])
    exchange = int(row["exchange_db"])
    dose = 0.0
    for reading in row["readings"]:
        allowed = 480.0 / 2.0 ** ((int(reading["level_db"]) - criterion) / exchange)
        dose += int(reading["period_minutes"]) / allowed
    return dose


def _with_dose(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "noise_readings", "survey_id", "readings", "period_minutes")
    for row in rows:
        readings = row["readings"]
        row["sampled_minutes"] = sum(int(r["period_minutes"]) for r in readings)
        dose = _dose_fraction(row)
        row["derived_dose_bp"] = round(dose * 10_000) if readings else None
        row["derived_twa_db_milli"] = (
            round((int(row["criterion_db"]) + int(row["exchange_db"]) * math.log2(dose)) * 1000)
            if dose > 0
            else None
        )
        row["peak_db"] = max(int(r["level_db"]) for r in readings) if readings else None
    return rows


def get_survey(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM noise_surveys WHERE code = ?", code, "noise survey", "survey code"
    )
    return _with_dose(store, [row])[0]


def list_surveys(
    store: Store, area: str | None = None, task: str | None = None, status: str | None = None
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM noise_surveys",
        [
            ("area = ?", area.strip() if area else None),
            specs.member_filter("task = ?", task, specs.NOISE_TASKS, "task"),
            specs.member_filter("status = ?", status, specs.NOISE_STATUSES, "status"),
        ],
        "surveyed_on DESC, code",
    )
    return _with_dose(store, rows)


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    survey_code: str,
    period_minutes: int,
    level_db: int,
    location: str = "",
) -> dict[str, Any]:
    """Add one timed sound-level reading to an open survey. The
    sampled minutes may not exceed the shift the survey covers."""
    cleaned = clean_code(code, "reading code")
    if period_minutes <= 0:
        raise ValidationError(f"period must be positive minutes, got {period_minutes}")
    if not 0 <= level_db <= 140:
        raise ValidationError(f"level must be 0..140 dB, got {level_db}")
    with store.audited(actor, "record_reading", "noise_survey", survey_code) as entry:
        survey = get_survey(store, survey_code)
        entry.code = survey["code"]
        if survey["status"] != "open":
            raise ConflictError(f"survey {survey['code']} is reported; readings are closed")
        total = int(survey["sampled_minutes"]) + period_minutes
        if total > int(survey["shift_minutes"]):
            raise ConflictError(
                f"readings would cover {total} of {survey['shift_minutes']} shift minutes"
            )
        entry.detail = f"minutes={period_minutes} db={level_db}"
        store.insert_audited_row(
            entry,
            "noise_readings",
            {
                "code": cleaned,
                "survey_id": survey["id"],
                "period_minutes": period_minutes,
                "level_db": level_db,
                "location": location.strip(),
            },
            "noise reading",
            cleaned,
        )
    return get_survey(store, survey_code)


def report_survey(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Report a survey once readings cover at least three quarters
    of the shift, recording the derived dose, TWA and verdict."""
    with store.audited(actor, "report", "noise_survey", code) as entry:
        survey = get_survey(store, code)
        entry.code = survey["code"]
        if survey["status"] != "open":
            raise ConflictError(f"survey {survey['code']} is already reported")
        if int(survey["sampled_minutes"]) * 4 < int(survey["shift_minutes"]) * 3:
            raise ConflictError(
                f"survey {survey['code']} covers {survey['sampled_minutes']} of "
                f"{survey['shift_minutes']} minutes; three quarters required"
            )
        dose_bp = int(survey["derived_dose_bp"])
        if dose_bp > 10_000:
            verdict = "over_dose"
        elif dose_bp >= 5_000:
            verdict = "action_level"
        else:
            verdict = "within"
        entry.detail = f"dose_bp={dose_bp} verdict={verdict}"
        store.conn.execute(
            "UPDATE noise_surveys SET status = 'reported', dose_bp = ?, "
            "twa_db_milli = ?, verdict = ? WHERE id = ?",
            (dose_bp, survey["derived_twa_db_milli"], verdict, survey["id"]),
        )
    return get_survey(store, code)


def noise_report(store: Store) -> dict[str, Any]:
    """Reported surveys by area with mean dose and over-dose count,
    plus the task with the highest mean dose."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS surveys, SUM(status = 'reported') AS reported, "
        "SUM(verdict = 'over_dose') AS over_dose, "
        "COALESCE(AVG(dose_bp), 0) AS avg_dose_bp FROM noise_surveys"
    )
    by_area = store.rows(
        "SELECT area, COUNT(*) AS surveys, "
        "CAST(AVG(dose_bp) AS INTEGER) AS avg_dose_bp, "
        "SUM(verdict = 'over_dose') AS over_dose FROM noise_surveys "
        "WHERE status = 'reported' GROUP BY area ORDER BY avg_dose_bp DESC, area"
    )
    worst_task = store.one(
        "SELECT task, CAST(AVG(dose_bp) AS INTEGER) AS avg_dose_bp "
        "FROM noise_surveys WHERE status = 'reported' GROUP BY task "
        "ORDER BY avg_dose_bp DESC, task LIMIT 1"
    )
    reported = int(totals["reported"] or 0)
    return {
        "surveys": int(totals["surveys"]),
        "reported": reported,
        "over_dose": int(totals["over_dose"] or 0),
        "avg_dose_bp": int(float(totals["avg_dose_bp"])) if reported else 0,
        "by_area": by_area,
        "worst_task": worst_task,
    }
