"""Respirable silica exposure sampling: a personal sample for one
worker and task, built from timed concentration readings.

The 8-hour time-weighted average divides the concentration-minutes
by 480 regardless of shift length, so a short high-exposure task
cannot hide inside a long quiet shift. The verdict compares that
average with the limit recorded on the sample: at or above half
the limit is the action level, above the limit is over."""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today

_TWA_MINUTES = 480


def create_sample(
    store: Store,
    actor: str | None,
    code: str,
    area: str,
    task: str,
    worker: str,
    sampled_on: str | None = None,
    shift_minutes: int = 480,
    limit_ug_m3: int = 50,
    notes: str = "",
) -> dict[str, Any]:
    """Open a silica sample for one worker performing one task."""
    cleaned = clean_code(code, "sample code")
    place = clean_text(area, "sample area")
    chosen_task = specs.check_member(task, specs.SILICA_TASKS, "task")
    person = clean_text(worker, "worker")
    if not 1 <= shift_minutes <= 960:
        raise ValidationError(f"shift must be 1..960 minutes, got {shift_minutes}")
    if limit_ug_m3 <= 0:
        raise ValidationError(f"limit must be positive ug/m3, got {limit_ug_m3}")
    day = date_or_today(sampled_on, "sampled on")
    store.insert_audited(
        actor,
        "silica_sample",
        cleaned,
        f"area={place} task={chosen_task} worker={person}",
        "silica_samples",
        {
            "code": cleaned,
            "area": place,
            "task": chosen_task,
            "worker": person,
            "sampled_on": day,
            "shift_minutes": shift_minutes,
            "limit_ug_m3": limit_ug_m3,
            "notes": notes.strip(),
        },
        "silica sample",
    )
    return get_sample(store, cleaned)


def _with_twa(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "silica_readings", "sample_id", "readings", "period_minutes")
    for row in rows:
        readings = row["readings"]
        sampled = sum(int(r["period_minutes"]) for r in readings)
        weighted = sum(int(r["period_minutes"]) * int(r["concentration_ug_m3"]) for r in readings)
        row["sampled_minutes"] = sampled
        row["derived_twa_ug_m3"] = weighted // _TWA_MINUTES if readings else None
        row["peak_ug_m3"] = (
            max(int(r["concentration_ug_m3"]) for r in readings) if readings else None
        )
    return rows


def get_sample(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM silica_samples WHERE code = ?", code, "silica sample", "sample code"
    )
    return _with_twa(store, [row])[0]


def list_samples(
    store: Store, area: str | None = None, task: str | None = None, status: str | None = None
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM silica_samples",
        [
            ("area = ?", area.strip() if area else None),
            specs.member_filter("task = ?", task, specs.SILICA_TASKS, "task"),
            specs.member_filter("status = ?", status, specs.SILICA_STATUSES, "status"),
        ],
        "sampled_on DESC, code",
    )
    return _with_twa(store, rows)
