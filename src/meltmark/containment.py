"""Safe-launch containment: 100% inspection of a part for a customer
after a launch or an escape. Exit criteria are stated up front --
inspected quantity and a defect ceiling -- and exit is gated on the
recorded inspections. Escapes during containment block exit outright;
extension needs a reason and a new review date."""

from typing import Any

from meltmark import customers, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    parse_date,
    require_non_negative,
    require_positive,
)


def create_plan(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    part_number: str,
    reason: str,
    exit_quantity: int,
    exit_defect_bp: int = 0,
    started_on: str | None = None,
    review_on: str | None = None,
) -> dict[str, Any]:
    why = specs.check_member(reason, specs.CONTAINMENT_REASONS, "containment reason")
    require_positive(exit_quantity, "exit quantity")
    if not 0 <= exit_defect_bp <= 10_000:
        raise ValidationError(f"exit defect ceiling must be 0..10000 bp, got {exit_defect_bp}")
    customer = customers.get_customer(store, customer_code)
    started = parse_date(started_on, "started on").isoformat() if started_on else utc_now()[:10]
    review = parse_date(review_on, "review on").isoformat() if review_on else None
    if review is not None and review < started:
        raise ValidationError("review date is before the start date")
    cleaned = clean_code(code, "containment plan code")
    store.insert_audited(
        actor,
        "containment_plan",
        cleaned,
        f"customer={customer['code']} part={part_number} reason={why}",
        "containment_plans",
        {
            "code": cleaned,
            "customer_id": customer["id"],
            "part_number": clean_text(part_number, "part number"),
            "reason": why,
            "started_on": started,
            "review_on": review,
            "exit_quantity": exit_quantity,
            "exit_defect_bp": exit_defect_bp,
        },
        "containment plan",
    )
    return get_plan(store, cleaned)


def get_plan(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT p.*, c.code AS customer_code FROM containment_plans p "
        "JOIN customers c ON c.id = p.customer_id WHERE p.code = ?",
        code, "containment plan", "containment plan code",
    )  # fmt: skip
    row["inspections"] = store.rows(
        "SELECT * FROM containment_inspections WHERE plan_id = ? ORDER BY inspected_on, code",
        (row["id"],),
    )
    row["inspected_total"] = sum(int(i["quantity_inspected"]) for i in row["inspections"])
    row["defects_total"] = sum(int(i["defects_found"]) for i in row["inspections"])
    row["escapes_total"] = sum(int(i["escapes"]) for i in row["inspections"])
    row["defect_bp"] = (
        row["defects_total"] * 10_000 // row["inspected_total"] if row["inspected_total"] else 0
    )
    row["exit_ready"] = (
        row["status"] != "exited"
        and row["inspected_total"] >= int(row["exit_quantity"])
        and row["defect_bp"] <= int(row["exit_defect_bp"])
        and row["escapes_total"] == 0
    )
    return row


def record_inspection(
    store: Store,
    actor: str | None,
    code: str,
    plan_code: str,
    quantity_inspected: int,
    defects_found: int = 0,
    escapes: int = 0,
    inspected_on: str | None = None,
    inspector: str = "",
) -> dict[str, Any]:
    require_positive(quantity_inspected, "inspected quantity")
    require_non_negative(defects_found, "defects found")
    require_non_negative(escapes, "escapes")
    if defects_found > quantity_inspected:
        raise ValidationError("defects found exceed quantity inspected")
    stamp = parse_date(inspected_on, "inspected on").isoformat() if inspected_on else utc_now()[:10]
    cleaned = clean_code(code, "containment inspection code")
    with store.audited(actor, "record", "containment_inspection", cleaned) as entry:
        plan = get_plan(store, plan_code)
        if plan["status"] == "exited":
            raise ConflictError(f"containment plan {plan['code']} has exited")
        entry.detail = (
            f"plan={plan['code']} inspected={quantity_inspected} "
            f"defects={defects_found} escapes={escapes}"
        )
        store.insert_audited_row(
            entry,
            "containment_inspections",
            {
                "code": cleaned,
                "plan_id": plan["id"],
                "inspected_on": stamp,
                "quantity_inspected": quantity_inspected,
                "defects_found": defects_found,
                "escapes": escapes,
                "inspector": inspector.strip(),
            },
            "containment inspection",
            cleaned,
        )
    return get_plan(store, plan_code)
