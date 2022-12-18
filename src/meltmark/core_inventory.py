"""Core defects, inventory by part, issues to molds, and assembly
checks. Inventory is derived in SQL from production and issues, so the
balance always reconciles with the records behind it.
"""

from typing import Any

from meltmark import core_shop, molds, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date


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
        "SELECT part_number, 0, quantity FROM core_issues "
        "UNION ALL "
        "SELECT item_code, delta_qty, 0 FROM inventory_adjustments "
        "WHERE item_kind = 'core_part'"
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


def issue_cores(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    mold_code: str,
    quantity: int,
    issued_on: str,
) -> dict[str, Any]:
    """Issue cores from stock into a prepared mold. The issue may not
    exceed cores on hand for the part, checked inside the transaction
    so two issues cannot spend the same cores."""
    code = clean_code(code, "core issue code")
    part = clean_text(part_number, "part number")
    if quantity < 1:
        raise ValidationError(f"issue quantity must be at least 1, got {quantity}")
    issued_day = parse_date(issued_on, "issued on")
    with store.audited(actor, "issue_cores", "mold", mold_code) as entry:
        mold = molds.get_mold(store, mold_code)
        entry.code = mold["code"]
        entry.detail = f"{part} x{quantity}"
        molds.require_prepared(mold, "cores are issued into prepared molds")
        on_hand = int(inventory_for_part(store, part)["on_hand"])
        if quantity > on_hand:
            raise ConflictError(f"cannot issue {quantity} cores of {part}: {on_hand} on hand")
        store.insert_unique(
            "INSERT INTO core_issues (code, part_number, mold_id, quantity, "
            "issued_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, part, mold["id"], quantity, issued_day.isoformat(), entry.actor, utc_now()),
            "core issue",
            code,
        )
    result = inventory_for_part(store, part)
    result["issue_code"] = code
    result["mold_code"] = mold_code.strip().upper()
    return result


def assembly_check(
    store: Store,
    actor: str | None,
    code: str,
    mold_code: str,
    required_cores: int,
    found_cores: int,
    checked_on: str,
    part_number: str = "",
    notes: str = "",
) -> dict[str, Any]:
    """Check a mold's core assembly before closing: found cores against
    the required count. A short or over-full mold fails loudly in the
    verdict; the check itself is always recorded."""
    code = clean_code(code, "assembly check code")
    if required_cores < 0 or found_cores < 0:
        raise ValidationError("core counts must not be negative")
    checked_day = parse_date(checked_on, "checked on")
    verdict = "pass" if found_cores == required_cores else "fail"
    with store.audited(actor, "assembly_check", "mold", mold_code) as entry:
        mold = molds.get_mold(store, mold_code)
        entry.code = mold["code"]
        entry.detail = f"required={required_cores} found={found_cores} {verdict}"
        store.insert_unique(
            "INSERT INTO core_assembly_checks (code, mold_id, part_number, "
            "required_cores, found_cores, verdict, checked_on, actor, notes, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                mold["id"],
                part_number.strip(),
                required_cores,
                found_cores,
                verdict,
                checked_day.isoformat(),
                entry.actor,
                notes.strip(),
                utc_now(),
            ),
            "assembly check",
            code,
        )
    return get_assembly_check(store, code)


def get_assembly_check(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "assembly check code")
    check = store.one_or_raise(
        "SELECT c.*, m.code AS mold_code FROM core_assembly_checks c "
        "JOIN molds m ON m.id = c.mold_id WHERE c.code = ?",
        (cleaned,),
        "assembly check",
        cleaned,
    )
    check["variance"] = check["found_cores"] - check["required_cores"]
    return check


def list_assembly_checks(
    store: Store, mold_code: str | None = None, verdict: str | None = None
) -> list[dict[str, Any]]:
    mold_filter = clean_code(mold_code, "mold code") if mold_code else None
    verdict_filter = specs.check_member(verdict, ("pass", "fail"), "verdict") if verdict else None
    rows = store.rows(
        "SELECT c.*, m.code AS mold_code FROM core_assembly_checks c "
        "JOIN molds m ON m.id = c.mold_id "
        "WHERE (? IS NULL OR m.code = ?) AND (? IS NULL OR c.verdict = ?) "
        "ORDER BY c.checked_on, c.code",
        (mold_filter, mold_filter, verdict_filter, verdict_filter),
    )
    for row in rows:
        row["variance"] = row["found_cores"] - row["required_cores"]
    return rows
