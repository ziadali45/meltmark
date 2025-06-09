"""Pattern racks: storage racks, pattern condition inspections,
repairs and loans to moulding.

A rack records its pattern capacity. Inspections judge pattern
condition, repairs track open work and cost, and loans track
patterns out to moulding with due dates so overdue patterns are
visible before a job waits on them."""

from typing import Any

from meltmark import specs
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, require_positive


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
