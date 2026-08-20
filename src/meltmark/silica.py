"""Respirable silica exposure sampling: a personal sample for one
worker and task, built from timed concentration readings.

The 8-hour time-weighted average divides the concentration-minutes
by 480 regardless of shift length, so a short high-exposure task
cannot hide inside a long quiet shift. The verdict compares that
average with the limit recorded on the sample: at or above half
the limit is the action level, above the limit is over."""

from typing import Any

from meltmark import exposure, specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store

_TWA_MINUTES = 480


def create_sample(
    store: Store,
    actor: str | None,
    code: str,
    area: str,
    sampled_task: str,
    worker: str,
    sampled_on: str | None = None,
    shift_minutes: int = 480,
    limit_ug_m3: int = 50,
    notes: str = "",
) -> dict[str, Any]:
    """Open a silica sample for one worker performing one task."""
    if limit_ug_m3 <= 0:
        raise ValidationError(f"limit must be positive ug/m3, got {limit_ug_m3}")
    return exposure.open_survey(
        store,
        actor,
        code,
        area,
        specs.check_member(sampled_task, specs.SILICA_TASKS, "task"),
        worker,
        entity="silica_sample",
        table="silica_samples",
        label="silica sample",
        code_label="sample code",
        area_label="sample area",
        group_column="task",
        day_column="sampled_on",
        day_value=sampled_on,
        day_label="sampled on",
        shift_minutes=shift_minutes,
        extra={"limit_ug_m3": limit_ug_m3, "notes": notes.strip()},
        load=get_sample,
    )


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


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    sample_code: str,
    period_minutes: int,
    concentration_ug_m3: int,
    location: str = "",
) -> dict[str, Any]:
    """Add one timed concentration reading to an open sample. The
    sampled minutes may not exceed the shift the sample covers."""
    if concentration_ug_m3 < 0:
        raise ValidationError(
            f"concentration must not be negative ug/m3, got {concentration_ug_m3}"
        )
    exposure.record_timed_reading(
        store,
        actor,
        entity="silica_sample",
        readings_table="silica_readings",
        reading_label="silica reading",
        code=code,
        survey_code=sample_code,
        load=get_sample,
        period_minutes=period_minutes,
        values={"concentration_ug_m3": concentration_ug_m3, "location": location.strip()},
        detail=f"minutes={period_minutes} ug_m3={concentration_ug_m3}",
        parent_column="sample_id",
        subject_label="sample",
    )
    return get_sample(store, sample_code)


def _report_outcome(sample: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    twa = int(sample["derived_twa_ug_m3"])
    limit = int(sample["limit_ug_m3"])
    verdict = "over_limit" if twa > limit else "action_level" if twa * 2 >= limit else "within"
    return f"twa={twa} limit={limit} verdict={verdict}", {"twa_ug_m3": twa, "verdict": verdict}


def report_sample(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Report a sample once readings cover at least three quarters
    of the shift, recording the derived TWA and its verdict."""
    return exposure.report_survey(
        store,
        actor,
        code,
        entity="silica_sample",
        table="silica_samples",
        load=get_sample,
        outcome=_report_outcome,
        coverage_label="sample",
    )


def silica_report(store: Store) -> dict[str, Any]:
    """Reported samples by area with mean TWA and over-limit count,
    plus the task with the highest mean TWA."""
    return exposure.area_report(
        store,
        "silica_samples",
        "twa_ug_m3",
        "over_limit",
        "task",
        "avg_twa_milli",
        "worst_task",
        scale=1000,
        count_key="samples",
    )
