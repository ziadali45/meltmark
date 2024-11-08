"""Lifting equipment register: slings, shackles, hooks and chain
blocks with rated loads and thorough-examination intervals.

A passed inspection returns the item to service and sets the next
due date one interval ahead; a failed inspection quarantines it
until a later pass. Overdue is derived against an explicit as-of
date, never the wall clock, so reports are reproducible."""

from datetime import date
from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, date_or_today, require_positive


def create_equipment(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    rated_kg: int,
    description: str = "",
    interval_days: int = 180,
    next_due_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Register one lifting item with its rated load and interval."""
    cleaned = clean_code(code, "equipment code")
    chosen = specs.check_member(kind, specs.LIFTING_KINDS, "lifting kind")
    require_positive(rated_kg, "rated load")
    require_positive(interval_days, "inspection interval")
    due = date_or_today(next_due_on, "next due on") if next_due_on else None
    with store.audited(actor, "create", "lifting_equipment", cleaned) as entry:
        entry.detail = f"kind={chosen} rated_kg={rated_kg}"
        store.insert_unique(
            "INSERT INTO lifting_equipment (code, kind, description, rated_kg, "
            "interval_days, next_due_on, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                chosen,
                description.strip(),
                rated_kg,
                interval_days,
                due,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "lifting equipment",
            cleaned,
        )
    return get_equipment(store, cleaned)


def _decorate(store: Store, rows: Rows, as_of: str | None) -> Rows:
    store.attach_children(
        rows, "lifting_inspections", "equipment_id", "inspections", "inspected_on, code"
    )
    for row in rows:
        row["inspection_count"] = len(row["inspections"])
        row["last_result"] = row["inspections"][-1]["result"] if row["inspections"] else None
        due = row["next_due_on"]
        row["overdue"] = bool(as_of and due and row["status"] == "in_service" and str(due) < as_of)
        row["days_overdue"] = (
            (date.fromisoformat(as_of) - date.fromisoformat(str(due))).days
            if row["overdue"] and as_of and due
            else 0
        )
    return rows


def get_equipment(store: Store, code: str, as_of: str | None = None) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM lifting_equipment WHERE code = ?",
        code,
        "lifting equipment",
        "equipment code",
    )
    return _decorate(store, [row], as_of)[0]


def list_equipment(
    store: Store,
    kind: str | None = None,
    status: str | None = None,
    as_of: str | None = None,
    overdue_only: bool = False,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM lifting_equipment",
        [
            specs.member_filter("kind = ?", kind, specs.LIFTING_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.LIFTING_STATUSES, "status"),
        ],
        "next_due_on, code",
    )
    decorated = _decorate(store, rows, as_of)
    if overdue_only:
        if not as_of:
            raise ValidationError("overdue listing needs an as-of date")
        decorated = [row for row in decorated if row["overdue"]]
    return decorated
