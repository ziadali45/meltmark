"""Weld repair of castings under a qualified procedure.

A repair moves planned -> welded -> inspected -> accepted or
rejected. Acceptance requires a recorded post-weld inspection
result; a repair welded without customer approval where the
drawing requires it stays visible in the report.
"""

from typing import Any

from meltmark import lots, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today


def plan_repair(
    store: Store,
    actor: str | None,
    code: str,
    lot_code: str,
    defect: str,
    procedure_code: str,
    customer_approved: bool = False,
    planned_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "repair code")
    with store.audited(actor, "plan", "weld_repair", code) as entry:
        lot = lots.get_lot(store, lot_code)
        entry.detail = f"{lot['code']} {defect.strip()}"
        store.insert_unique(
            "INSERT INTO weld_repairs (code, lot_id, defect, procedure_code, "
            "customer_approved, planned_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                lot["id"],
                clean_text(defect, "defect"),
                clean_text(procedure_code, "procedure code"),
                1 if customer_approved else 0,
                date_or_today(planned_on, "planned on"),
                entry.actor,
                utc_now(),
            ),
            "weld repair",
            code,
        )
    return get_repair(store, code)


def get_repair(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT w.*, l.code AS lot_code FROM weld_repairs w "
        "JOIN lots l ON l.id = w.lot_id WHERE w.code = ?",
        code,
        "weld repair",
        "repair code",
    )


def record_weld(
    store: Store, actor: str | None, code: str, welder: str, welded_on: str | None = None
) -> dict[str, Any]:
    with store.audited(actor, "weld", "weld_repair", code) as entry:
        repair = get_repair(store, code)
        entry.code = repair["code"]
        entry.detail = welder.strip()
        if repair["status"] != "planned":
            raise ConflictError(f"repair {repair['code']} is {repair['status']}")
        store.conn.execute(
            "UPDATE weld_repairs SET status = 'welded', welder = ?, welded_on = ? WHERE id = ?",
            (clean_text(welder, "welder"), date_or_today(welded_on, "welded on"), repair["id"]),
        )
    return get_repair(store, code)


def inspect_repair(
    store: Store, actor: str | None, code: str, method: str, result: str
) -> dict[str, Any]:
    if result not in ("pass", "fail"):
        raise ValidationError("inspection result must be pass or fail")
    with store.audited(actor, "inspect", "weld_repair", code) as entry:
        repair = get_repair(store, code)
        entry.code = repair["code"]
        entry.detail = f"{method.strip()} {result}"
        if repair["status"] != "welded":
            raise ConflictError(f"repair {repair['code']} is {repair['status']}, not welded")
        store.conn.execute(
            "UPDATE weld_repairs SET status = ?, inspection_method = ?, "
            "inspection_result = ? WHERE id = ?",
            (
                "accepted" if result == "pass" else "rejected",
                clean_text(method, "inspection method"),
                result,
                repair["id"],
            ),
        )
    return get_repair(store, code)


def repair_report(store: Store) -> dict[str, Any]:
    rows = store.rows(
        "SELECT w.*, l.code AS lot_code FROM weld_repairs w "
        "JOIN lots l ON l.id = w.lot_id ORDER BY w.planned_on, w.code"
    )
    by_status = {status: 0 for status in specs.WELD_REPAIR_STATUSES}
    for row in rows:
        by_status[str(row["status"])] += 1
    decided = by_status["accepted"] + by_status["rejected"]
    return {
        "total": len(rows),
        "by_status": by_status,
        "acceptance_bp": by_status["accepted"] * 10_000 // decided if decided else None,
        "awaiting_inspection": [row["code"] for row in rows if row["status"] == "welded"],
        "without_customer_approval": [row["code"] for row in rows if not row["customer_approved"]],
    }
