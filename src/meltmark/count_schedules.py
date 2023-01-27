"""Recurring cycle-count schedules.

A schedule declares how often one kind of stock is counted. Running a
due schedule creates a normal count session (with its expected-quantity
snapshot) and advances the next due date by the interval from the run
date, so a late count does not compress the following cycle.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from meltmark import cycle_counts, specs
from meltmark.errors import ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, parse_date


def create_schedule(
    store: Store,
    actor: str | None,
    code: str,
    item_kind: str,
    interval_days: int,
    first_due_on: str,
    notes: str = "",
) -> dict[str, Any]:
    """Create an active recurring count schedule for one stock kind."""
    code = clean_code(code, "count schedule code")
    kind = specs.check_member(item_kind, specs.COUNT_KINDS, "count kind")
    if interval_days < 1:
        raise ValidationError(f"interval days must be at least 1, got {interval_days}")
    due = parse_date(first_due_on, "first due on")
    with store.audited(actor, "create_schedule", "count_schedule", code) as entry:
        entry.detail = f"kind={kind} every={interval_days}d"
        store.insert_unique(
            "INSERT INTO count_schedules (code, item_kind, interval_days, "
            "next_due_on, actor, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, kind, interval_days, due.isoformat(), entry.actor, notes.strip(), utc_now()),
            "count schedule",
            code,
        )
    return get_schedule(store, code)


def get_schedule(store: Store, code: str) -> dict[str, Any]:
    schedule_code = clean_code(code, "count schedule code")
    return store.one_or_raise(
        "SELECT * FROM count_schedules WHERE code = ?",
        (schedule_code,),
        "count schedule",
        schedule_code,
    )


def list_schedules(store: Store, status: str | None = None) -> list[dict[str, Any]]:
    if status is not None and status not in ("active", "paused"):
        raise ValidationError(f"schedule status must be active or paused, got {status!r}")
    return store.filtered(
        "SELECT * FROM count_schedules",
        [("status = ?", status)],
        "next_due_on, code",
    )


def due_schedules(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    """Active schedules due on or before the given date, oldest first."""
    day = parse_date(as_of, "as of") if as_of else date.today()
    return store.rows(
        "SELECT * FROM count_schedules WHERE status = 'active' "
        "AND next_due_on <= ? ORDER BY next_due_on, code",
        (day.isoformat(),),
    )


def run_schedule(
    store: Store,
    actor: str | None,
    code: str,
    session_code: str,
    run_on: str,
) -> dict[str, Any]:
    """Run one schedule now: create its count session and advance due date.

    The session snapshots expected quantities through the normal count
    flow; the schedule records which session it produced.
    """
    schedule = get_schedule(store, code)
    if schedule["status"] != "active":
        raise ValidationError(f"count schedule {code} is {schedule['status']}; cannot run")
    run_day = parse_date(run_on, "run on")
    session = cycle_counts.create_session(
        store, actor, session_code, schedule["item_kind"], run_day.isoformat()
    )
    next_due = run_day + timedelta(days=int(schedule["interval_days"]))
    with store.audited(actor, "run_schedule", "count_schedule", code) as entry:
        entry.detail = f"session={session['code']} next_due={next_due.isoformat()}"
        store.conn.execute(
            "UPDATE count_schedules SET next_due_on = ?, last_session_code = ? WHERE code = ?",
            (next_due.isoformat(), session["code"], schedule["code"]),
        )
    return {"schedule": get_schedule(store, code), "session": session}


def set_schedule_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Pause or resume a schedule; paused schedules never come due."""
    if status not in ("active", "paused"):
        raise ValidationError(f"schedule status must be active or paused, got {status!r}")
    schedule = get_schedule(store, code)
    with store.audited(actor, "schedule_status", "count_schedule", code) as entry:
        entry.detail = f"{schedule['status']} -> {status}"
        store.conn.execute(
            "UPDATE count_schedules SET status = ? WHERE code = ?",
            (status, schedule["code"]),
        )
    return get_schedule(store, code)
