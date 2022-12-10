"""Core defects, inventory by part, issues to molds, and assembly
checks. Inventory is derived in SQL from production and issues, so the
balance always reconciles with the records behind it.
"""

from typing import Any

from meltmark import core_shop, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text


def record_defect(
    store: Store,
    actor: str | None,
    code: str,
    production_code: str,
    reason: str,
    quantity: int,
    notes: str = "",
) -> dict[str, Any]:
    """Classify scrap from a production batch by reason. Classified
    defects may not exceed the batch's scrap count, so the defect
    breakdown always reconciles with the batch total."""
    code = clean_code(code, "core defect code")
    reason = specs.check_member(reason, specs.CORE_DEFECT_REASONS, "defect reason")
    if quantity < 1:
        raise ValidationError(f"defect quantity must be at least 1, got {quantity}")
    with store.audited(actor, "record_defect", "core_production", production_code) as entry:
        batch = core_shop.get_production(store, production_code)
        entry.code = batch["code"]
        entry.detail = f"{reason} x{quantity}"
        classified = int(batch["defect_quantity"])
        if classified + quantity > int(batch["quantity_scrap"]):
            raise ConflictError(
                f"batch {batch['code']} scrapped {batch['quantity_scrap']} cores, "
                f"{classified} already classified; {quantity} more does not fit"
            )
        store.insert_unique(
            "INSERT INTO core_defects (code, production_id, reason, quantity, "
            "notes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (code, batch["id"], reason, quantity, notes.strip(), utc_now()),
            "core defect",
            code,
        )
    return core_shop.get_production(store, production_code)


def defect_report(store: Store, part_number: str | None = None) -> dict[str, Any]:
    """Defect counts by reason with share of classified defects in basis
    points, plus the unclassified scrap still to explain."""
    part = part_number.strip() if part_number else None
    by_reason = store.rows(
        "SELECT d.reason, SUM(d.quantity) AS quantity FROM core_defects d "
        "JOIN core_production p ON p.id = d.production_id "
        "WHERE (? IS NULL OR p.part_number = ?) GROUP BY d.reason "
        "ORDER BY quantity DESC, d.reason",
        (part, part),
    )
    totals = store.aggregate(
        "SELECT COALESCE(SUM(quantity_good), 0) AS good, "
        "COALESCE(SUM(quantity_scrap), 0) AS scrap FROM core_production "
        "WHERE (? IS NULL OR part_number = ?)",
        (part, part),
    )
    classified = sum(int(row["quantity"]) for row in by_reason)
    for row in by_reason:
        row["share_bp"] = int(row["quantity"]) * 10_000 // classified if classified else 0
    made = int(totals["good"]) + int(totals["scrap"])
    return {
        "part_number": part,
        "by_reason": by_reason,
        "classified": classified,
        "unclassified_scrap": int(totals["scrap"]) - classified,
        "good": totals["good"],
        "scrap": totals["scrap"],
        "scrap_bp": int(totals["scrap"]) * 10_000 // made if made else 0,
    }


def core_inventory(store: Store, part_number: str | None = None) -> list[dict[str, Any]]:
    """Cores on hand by part: good production minus issues to molds, one
    grouped query over both record sets."""
    part = part_number.strip() if part_number else None
    return store.rows(
        "SELECT part_number, SUM(produced) AS produced_good, "
        "SUM(issued) AS issued, SUM(produced) - SUM(issued) AS on_hand FROM ("
        "SELECT part_number, quantity_good AS produced, 0 AS issued "
        "FROM core_production "
        "UNION ALL "
        "SELECT part_number, 0, quantity FROM core_issues"
        ") WHERE (? IS NULL OR part_number = ?) "
        "GROUP BY part_number ORDER BY part_number",
        (part, part),
    )


def inventory_for_part(store: Store, part_number: str) -> dict[str, Any]:
    part = clean_text(part_number, "part number")
    rows = core_inventory(store, part)
    if rows:
        return rows[0]
    return {"part_number": part, "produced_good": 0, "issued": 0, "on_hand": 0}
