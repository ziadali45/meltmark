"""Lifting equipment register: slings, shackles, hooks and chain
blocks with rated loads and thorough-examination intervals.

A passed inspection returns the item to service and sets the next
due date one interval ahead; a failed inspection quarantines it
until a later pass. Overdue is derived against an explicit as-of
date, never the wall clock, so reports are reproducible."""

from datetime import date, timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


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


def record_inspection(
    store: Store,
    actor: str | None,
    code: str,
    equipment_code: str,
    inspector: str,
    result: str,
    inspected_on: str | None = None,
    defects: str = "",
) -> dict[str, Any]:
    """Record a thorough examination. A pass returns the item to
    service with the next due date one interval ahead; a fail
    quarantines it and needs the defects stated."""
    cleaned = clean_code(code, "inspection code")
    examiner = clean_text(inspector, "inspector")
    outcome = specs.check_member(result, specs.LIFTING_RESULTS, "inspection result")
    if outcome == "fail" and not defects.strip():
        raise ValidationError("a failed lifting inspection needs its defects stated")
    day = date_or_today(inspected_on, "inspected on")
    with store.audited(actor, "inspect", "lifting_equipment", equipment_code) as entry:
        item = get_equipment(store, equipment_code)
        entry.code = item["code"]
        if item["status"] == "retired":
            raise ConflictError(f"equipment {item['code']} is retired; inspections closed")
        entry.detail = f"result={outcome} inspector={examiner}"
        store.insert_unique(
            "INSERT INTO lifting_inspections (code, equipment_id, inspected_on, "
            "inspector, result, defects, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                item["id"],
                day,
                examiner,
                outcome,
                defects.strip(),
                entry.actor,
                utc_now(),
            ),
            "lifting inspection",
            cleaned,
        )
        if outcome == "pass":
            due = date.fromisoformat(day) + timedelta(days=int(item["interval_days"]))
            store.conn.execute(
                "UPDATE lifting_equipment SET status = 'in_service', next_due_on = ? WHERE id = ?",
                (due.isoformat(), item["id"]),
            )
        else:
            store.conn.execute(
                "UPDATE lifting_equipment SET status = 'quarantined' WHERE id = ?",
                (item["id"],),
            )
    return get_equipment(store, equipment_code)


def retire_equipment(store: Store, actor: str | None, code: str, reason: str) -> dict[str, Any]:
    """Retire an item permanently, with the reason on record."""
    stated = clean_text(reason, "retirement reason")
    with store.audited(actor, "retire", "lifting_equipment", code) as entry:
        item = get_equipment(store, code)
        entry.code = item["code"]
        if item["status"] == "retired":
            raise ConflictError(f"equipment {item['code']} is already retired")
        entry.detail = f"reason={stated}"
        store.conn.execute(
            "UPDATE lifting_equipment SET status = 'retired', notes = ? WHERE id = ?",
            (stated, item["id"]),
        )
    return get_equipment(store, code)


def lifting_report(store: Store, as_of: str) -> dict[str, Any]:
    """Register state at an explicit date: overdue and quarantined
    items named, never silently counted from the wall clock."""
    day = date_or_today(as_of, "as of")
    totals = store.aggregate(
        "SELECT COUNT(*) AS items, SUM(status = 'in_service') AS in_service, "
        "SUM(status = 'quarantined') AS quarantined, "
        "SUM(status = 'retired') AS retired FROM lifting_equipment"
    )
    overdue = list_equipment(store, as_of=day, overdue_only=True)
    return {
        "as_of": day,
        "items": int(totals["items"]),
        "in_service": int(totals["in_service"] or 0),
        "quarantined": int(totals["quarantined"] or 0),
        "retired": int(totals["retired"] or 0),
        "overdue": [
            {
                "code": row["code"],
                "next_due_on": row["next_due_on"],
                "days_overdue": row["days_overdue"],
            }
            for row in overdue
        ],
    }
