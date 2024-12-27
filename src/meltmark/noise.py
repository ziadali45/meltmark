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
from meltmark.errors import ValidationError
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
