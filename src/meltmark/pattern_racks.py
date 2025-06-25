"""Pattern racks: storage racks, pattern condition inspections,
repairs and loans to moulding.

A rack records its pattern capacity. Inspections judge pattern
condition, repairs track open work and cost, and loans track
patterns out to moulding with due dates so overdue patterns are
visible before a job waits on them."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, require_positive


def register_rack(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    capacity: int,
    notes: str = "",
) -> dict[str, Any]:
    """Register one pattern storage rack with its capacity."""
    cleaned = clean_code(code, "pattern rack code")
    require_positive(capacity, "rack capacity")
    store.insert_audited(
        actor,
        "pattern_rack",
        cleaned,
        f"capacity={capacity}",
        "pattern_racks",
        {
            "code": cleaned,
            "name": clean_text(name, "rack name"),
            "status": "open",
            "capacity": capacity,
            "notes": notes.strip(),
        },
        "pattern rack",
    )
    return rack(store, cleaned)


def _with_activity(store: Store, rows: Rows, as_of: str | None) -> Rows:
    day = as_of_date(as_of)
    store.attach_children(
        rows, "pattern_inspections", "rack_id", "inspections", "inspected_on, code"
    )
    store.attach_children(rows, "pattern_repairs", "rack_id", "repairs", "opened_on, code")
    store.attach_children(rows, "pattern_loans", "rack_id", "loans", "loaned_on, code")
    for row in rows:
        inspections = row["inspections"]
        row["inspection_count"] = len(inspections)
        row["repair_needed"] = [
            item["pattern_code"] for item in inspections if item["condition"] == "repair_needed"
        ]
        repairs = row["repairs"]
        row["open_repairs"] = sum(
            1 for item in repairs if item["status"] in ("open", "in_progress")
        )
        row["repair_cost_cents"] = sum(int(item["cost_cents"]) for item in repairs)
        loans = row["loans"]
        row["loans_out"] = sum(1 for item in loans if item["status"] == "out")
        row["overdue_loans"] = [
            item["code"]
            for item in loans
            if item["status"] == "out" and str(item["due_on"]) < day.isoformat()
        ]
        patterns = {str(item["pattern_code"]) for item in inspections}
        row["patterns_seen"] = len(patterns)
        row["capacity_used_bp"] = (
            len(patterns) * 10_000 // int(row["capacity"]) if row["capacity"] else None
        )
    return rows


def rack(store: Store, code: str, as_of: str | None = None) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM pattern_racks WHERE code = ?", code, "pattern rack", "rack code"
    )
    return _with_activity(store, [row], as_of)[0]


def racks(store: Store, status: str | None = None, as_of: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM pattern_racks",
        [specs.member_filter("status = ?", status, specs.RACK_STATUSES, "status")],
        "code",
    )
    return _with_activity(store, rows, as_of)


def record_inspection(
    store: Store,
    actor: str | None,
    code: str,
    rack_code: str,
    pattern_code: str,
    condition: str,
    inspected_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one pattern condition inspection at a rack."""
    cleaned = clean_code(code, "pattern inspection code")
    chosen = specs.check_member(condition, specs.PATTERN_CONDITIONS, "condition")
    day = date_or_today(inspected_on, "inspected on")
    with store.audited(actor, "pattern_inspection", "pattern_rack", rack_code) as entry:
        row = rack(store, rack_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"pattern rack {row['code']} is retired; inspections closed")
        entry.detail = f"inspection={cleaned} pattern={pattern_code.strip()} condition={chosen}"
        store.insert_audited_row(
            entry,
            "pattern_inspections",
            {
                "code": cleaned,
                "rack_id": row["id"],
                "pattern_code": clean_text(pattern_code, "pattern code"),
                "inspected_on": day,
                "condition": chosen,
                "notes": notes.strip(),
            },
            "pattern inspection",
            cleaned,
        )
    result = rack(store, rack_code)
    result["recorded_inspection"] = {"code": cleaned, "condition": chosen}
    return result


def open_repair(
    store: Store,
    actor: str | None,
    code: str,
    rack_code: str,
    pattern_code: str,
    opened_on: str | None = None,
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Open one pattern repair at a rack."""
    cleaned = clean_code(code, "pattern repair code")
    if cost_cents < 0:
        raise ValidationError("repair cost must not be negative")
    day = date_or_today(opened_on, "opened on")
    with store.audited(actor, "pattern_repair", "pattern_rack", rack_code) as entry:
        row = rack(store, rack_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"pattern rack {row['code']} is retired; repairs closed")
        entry.detail = f"repair={cleaned} pattern={pattern_code.strip()}"
        store.insert_audited_row(
            entry,
            "pattern_repairs",
            {
                "code": cleaned,
                "rack_id": row["id"],
                "pattern_code": clean_text(pattern_code, "pattern code"),
                "opened_on": day,
                "status": "open",
                "cost_cents": cost_cents,
                "notes": notes.strip(),
            },
            "pattern repair",
            cleaned,
        )
    return rack(store, rack_code)


def set_repair_status(
    store: Store, actor: str | None, code: str, status: str, cost_cents: int | None = None
) -> dict[str, Any]:
    """Move one pattern repair through open, in progress, done
    and cancelled. Done and cancelled are terminal."""
    cleaned = clean_code(code, "pattern repair code")
    chosen = specs.check_member(status, specs.PATTERN_REPAIR_STATUSES, "status")
    if cost_cents is not None and cost_cents < 0:
        raise ValidationError("repair cost must not be negative")
    row = store.by_code(
        "SELECT r.*, k.code AS rack_code FROM pattern_repairs r "
        "JOIN pattern_racks k ON k.id = r.rack_id WHERE r.code = ?",
        cleaned,
        "pattern repair",
        "repair code",
    )
    with store.audited(actor, "pattern_repair_status", "pattern_rack", row["rack_code"]) as entry:
        entry.code = row["rack_code"]
        if row["status"] in ("done", "cancelled") and chosen != row["status"]:
            raise ConflictError(f"pattern repair {cleaned} is {row['status']}; status is final")
        entry.detail = f"repair={cleaned} status {row['status']} -> {chosen}"
        if cost_cents is None:
            store.conn.execute(
                "UPDATE pattern_repairs SET status = ? WHERE id = ?", (chosen, row["id"])
            )
        else:
            store.conn.execute(
                "UPDATE pattern_repairs SET status = ?, cost_cents = ? WHERE id = ?",
                (chosen, cost_cents, row["id"]),
            )
    return rack(store, str(row["rack_code"]))


def loan_pattern(
    store: Store,
    actor: str | None,
    code: str,
    rack_code: str,
    pattern_code: str,
    borrower: str,
    due_on: str,
    loaned_on: str | None = None,
) -> dict[str, Any]:
    """Loan one pattern from a rack to moulding with a due date."""
    cleaned = clean_code(code, "pattern loan code")
    loan_day = date_or_today(loaned_on, "loaned on")
    due_day = date_or_today(due_on, "due on")
    if due_day < loan_day:
        raise ValidationError("pattern loan due date is before the loan date")
    with store.audited(actor, "pattern_loan", "pattern_rack", rack_code) as entry:
        row = rack(store, rack_code)
        entry.code = row["code"]
        if row["status"] != "open":
            raise ConflictError(f"pattern rack {row['code']} is {row['status']}; loans closed")
        entry.detail = f"loan={cleaned} pattern={pattern_code.strip()} due={due_day}"
        store.insert_audited_row(
            entry,
            "pattern_loans",
            {
                "code": cleaned,
                "rack_id": row["id"],
                "pattern_code": clean_text(pattern_code, "pattern code"),
                "borrower": clean_text(borrower, "borrower"),
                "loaned_on": loan_day,
                "due_on": due_day,
                "returned_on": "",
                "status": "out",
            },
            "pattern loan",
            cleaned,
        )
    return rack(store, rack_code)


def return_pattern(
    store: Store, actor: str | None, code: str, returned_on: str | None = None
) -> dict[str, Any]:
    """Return one loaned pattern to its rack."""
    cleaned = clean_code(code, "pattern loan code")
    day = date_or_today(returned_on, "returned on")
    row = store.by_code(
        "SELECT l.*, k.code AS rack_code FROM pattern_loans l "
        "JOIN pattern_racks k ON k.id = l.rack_id WHERE l.code = ?",
        cleaned,
        "pattern loan",
        "loan code",
    )
    with store.audited(actor, "pattern_return", "pattern_rack", row["rack_code"]) as entry:
        entry.code = row["rack_code"]
        if row["status"] == "returned":
            raise ConflictError(f"pattern loan {cleaned} is already returned")
        entry.detail = f"loan={cleaned} returned={day}"
        store.conn.execute(
            "UPDATE pattern_loans SET status = 'returned', returned_on = ? WHERE id = ?",
            (day, row["id"]),
        )
    return rack(store, str(row["rack_code"]))


def set_rack_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Open, close or retire one pattern rack. A retired rack is
    terminal."""
    chosen = specs.check_member(status, specs.RACK_STATUSES, "status")
    with store.audited(actor, "pattern_rack_status", "pattern_rack", code) as entry:
        row = rack(store, code)
        entry.code = row["code"]
        if row["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"pattern rack {row['code']} is retired; status is final")
        entry.detail = f"status {row['status']} -> {chosen}"
        store.conn.execute("UPDATE pattern_racks SET status = ? WHERE id = ?", (chosen, row["id"]))
    return rack(store, code)


def pattern_shop_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Repair-needed patterns, open repairs, overdue loans and
    rack capacity use."""
    day = as_of_date(as_of)
    rows = racks(store, as_of=day.isoformat())
    return {
        "as_of": day.isoformat(),
        "racks": len(rows),
        "repair_needed": [
            {"rack": row["code"], "pattern": pattern}
            for row in rows
            for pattern in row["repair_needed"]
        ],
        "open_repairs": sum(int(row["open_repairs"]) for row in rows),
        "repair_cost_cents": sum(int(row["repair_cost_cents"]) for row in rows),
        "loans_out": sum(int(row["loans_out"]) for row in rows),
        "overdue_loans": [
            {"rack": row["code"], "loan": loan} for row in rows for loan in row["overdue_loans"]
        ],
        "per_rack": [
            {
                "code": row["code"],
                "patterns_seen": row["patterns_seen"],
                "capacity_used_bp": row["capacity_used_bp"],
                "open_repairs": row["open_repairs"],
                "loans_out": row["loans_out"],
            }
            for row in rows
        ],
    }
