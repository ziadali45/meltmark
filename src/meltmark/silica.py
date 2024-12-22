"""Respirable silica exposure sampling: a personal sample for one
worker and task, built from timed concentration readings.

The 8-hour time-weighted average divides the concentration-minutes
by 480 regardless of shift length, so a short high-exposure task
cannot hide inside a long quiet shift. The verdict compares that
average with the limit recorded on the sample: at or above half
the limit is the action level, above the limit is over."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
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
    cleaned = clean_code(code, "reading code")
    if period_minutes <= 0:
        raise ValidationError(f"period must be positive minutes, got {period_minutes}")
    if concentration_ug_m3 < 0:
        raise ValidationError(
            f"concentration must not be negative ug/m3, got {concentration_ug_m3}"
        )
    with store.audited(actor, "record_reading", "silica_sample", sample_code) as entry:
        sample = get_sample(store, sample_code)
        entry.code = sample["code"]
        if sample["status"] != "open":
            raise ConflictError(f"sample {sample['code']} is reported; readings are closed")
        total = int(sample["sampled_minutes"]) + period_minutes
        if total > int(sample["shift_minutes"]):
            raise ConflictError(
                f"readings would cover {total} of {sample['shift_minutes']} shift minutes"
            )
        entry.detail = f"minutes={period_minutes} ug_m3={concentration_ug_m3}"
        store.insert_audited_row(
            entry,
            "silica_readings",
            {
                "code": cleaned,
                "sample_id": sample["id"],
                "period_minutes": period_minutes,
                "concentration_ug_m3": concentration_ug_m3,
                "location": location.strip(),
            },
            "silica reading",
            cleaned,
        )
    return get_sample(store, sample_code)


def report_sample(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Report a sample once readings cover at least three quarters
    of the shift, recording the derived TWA and its verdict."""
    with store.audited(actor, "report", "silica_sample", code) as entry:
        sample = get_sample(store, code)
        entry.code = sample["code"]
        if sample["status"] != "open":
            raise ConflictError(f"sample {sample['code']} is already reported")
        covered = int(sample["sampled_minutes"]) * 4
        if covered < int(sample["shift_minutes"]) * 3:
            raise ConflictError(
                f"sample {sample['code']} covers {sample['sampled_minutes']} of "
                f"{sample['shift_minutes']} minutes; three quarters required"
            )
        twa = int(sample["derived_twa_ug_m3"])
        limit = int(sample["limit_ug_m3"])
        verdict = "over_limit" if twa > limit else "action_level" if twa * 2 >= limit else "within"
        entry.detail = f"twa={twa} limit={limit} verdict={verdict}"
        store.conn.execute(
            "UPDATE silica_samples SET status = 'reported', twa_ug_m3 = ?, "
            "verdict = ? WHERE id = ?",
            (twa, verdict, sample["id"]),
        )
    return get_sample(store, code)


def silica_report(store: Store) -> dict[str, Any]:
    """Reported samples by area with mean TWA and over-limit count,
    plus the task with the highest mean TWA."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS samples, SUM(status = 'reported') AS reported, "
        "SUM(verdict = 'over_limit') AS over_limit, "
        "COALESCE(AVG(twa_ug_m3), 0) AS avg_twa FROM silica_samples"
    )
    by_area = store.rows(
        "SELECT area, COUNT(*) AS samples, "
        "CAST(AVG(twa_ug_m3) * 1000 AS INTEGER) AS avg_twa_milli, "
        "SUM(verdict = 'over_limit') AS over_limit FROM silica_samples "
        "WHERE status = 'reported' GROUP BY area ORDER BY avg_twa_milli DESC, area"
    )
    worst_task = store.one(
        "SELECT task, CAST(AVG(twa_ug_m3) * 1000 AS INTEGER) AS avg_twa_milli "
        "FROM silica_samples WHERE status = 'reported' GROUP BY task "
        "ORDER BY avg_twa_milli DESC, task LIMIT 1"
    )
    reported = int(totals["reported"] or 0)
    return {
        "samples": int(totals["samples"]),
        "reported": reported,
        "over_limit": int(totals["over_limit"] or 0),
        "avg_twa_milli": int(float(totals["avg_twa"]) * 1000) if reported else 0,
        "by_area": by_area,
        "worst_task": worst_task,
    }
