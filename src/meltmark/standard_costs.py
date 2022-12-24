"""Standard costs and cost rates: per-casting component standards actual
roll-ups are judged against, plus lab/overhead rates for actuals."""

from typing import Any

from meltmark import alloys, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, require_non_negative


def _total(row: dict[str, Any]) -> dict[str, Any]:
    components = sum(int(row[f"{name}_cents"]) for name in specs.COST_COMPONENTS)
    row["component_total_cents"] = components
    row["overhead_cents"] = (components * int(row["overhead_bp"]) + 5_000) // 10_000
    row["standard_total_cents"] = components + row["overhead_cents"]
    return row


def create_standard_cost(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    material_cents: int = 0,
    sand_cents: int = 0,
    lab_cents: int = 0,
    labour_cents: int = 0,
    energy_cents: int = 0,
    tooling_cents: int = 0,
    overhead_bp: int = 0,
    alloy_code: str | None = None,
) -> dict[str, Any]:
    """Declare the standard cost of one good casting of a part, by
    component. One active standard per part (and alloy, when named)."""
    code = clean_code(code, "standard cost code")
    part = clean_text(part_number, "part number")
    amounts = dict(
        zip(
            specs.COST_COMPONENTS,
            (material_cents, sand_cents, lab_cents, labour_cents, energy_cents, tooling_cents),
            strict=True,
        )
    )
    for name, amount in amounts.items():
        require_non_negative(amount, f"{name} standard cost")
    if not 0 <= overhead_bp <= 10_000:
        raise ValidationError(f"overhead must be 0-100%, got {overhead_bp} bp")
    with store.audited(actor, "create", "standard_cost", code) as entry:
        entry.detail = f"part={part}"
        alloy_id = alloys.require_alloy(store, alloy_code)["id"] if alloy_code else None
        clash = store.one(
            "SELECT code FROM standard_costs WHERE part_number = ? "
            "AND status = 'active' AND alloy_id IS ?",
            (part, alloy_id),
        )
        if clash is not None:
            raise ConflictError(f"part {part} already has active standard cost {clash['code']}")
        store.insert_unique(
            "INSERT INTO standard_costs (code, part_number, alloy_id, "
            "material_cents, sand_cents, lab_cents, labour_cents, "
            "energy_cents, tooling_cents, overhead_bp, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                part,
                alloy_id,
                material_cents,
                sand_cents,
                lab_cents,
                labour_cents,
                energy_cents,
                tooling_cents,
                overhead_bp,
                utc_now(),
            ),
            "standard cost",
            code,
        )
    return get_standard_cost(store, code)


def get_standard_cost(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "standard cost code")
    row = store.one_or_raise(
        "SELECT s.*, a.code AS alloy_code FROM standard_costs s "
        "LEFT JOIN alloys a ON a.id = s.alloy_id WHERE s.code = ?",
        (cleaned,),
        "standard cost",
        cleaned,
    )
    return _total(row)


def standard_for_part(
    store: Store, part_number: str, alloy_id: int | None = None
) -> dict[str, Any] | None:
    """The active standard for a part, preferring an alloy-specific one
    over a part-wide one."""
    row = store.one(
        "SELECT s.*, a.code AS alloy_code FROM standard_costs s "
        "LEFT JOIN alloys a ON a.id = s.alloy_id "
        "WHERE s.part_number = ? AND s.status = 'active' "
        "AND (? IS NULL OR s.alloy_id IS NULL OR s.alloy_id = ?) "
        "ORDER BY s.alloy_id IS NULL, s.id DESC LIMIT 1",
        (part_number.strip(), alloy_id, alloy_id),
    )
    return _total(row) if row else None


def retire_standard_cost(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.audited(actor, "retire", "standard_cost", code) as entry:
        standard = get_standard_cost(store, code)
        entry.code = standard["code"]
        if standard["status"] == "retired":
            raise ConflictError(f"standard cost {standard['code']} is already retired")
        store.conn.execute(
            "UPDATE standard_costs SET status = 'retired' WHERE id = ?",
            (standard["id"],),
        )
    return get_standard_cost(store, code)


def list_standard_costs(
    store: Store, part_number: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    part_filter = part_number.strip() if part_number else None
    status_filter = (
        specs.check_member(status, specs.STANDARD_COST_STATUSES, "standard status")
        if status
        else None
    )
    rows = store.rows(
        "SELECT s.*, a.code AS alloy_code FROM standard_costs s "
        "LEFT JOIN alloys a ON a.id = s.alloy_id "
        "WHERE (? IS NULL OR s.part_number = ?) AND (? IS NULL OR s.status = ?) "
        "ORDER BY s.part_number, s.code",
        (part_filter, part_filter, status_filter, status_filter),
    )
    return [_total(row) for row in rows]


def set_cost_rates(
    store: Store,
    actor: str | None,
    code: str,
    lab_reading_cents: int = 0,
    overhead_bp: int = 0,
) -> dict[str, Any]:
    """Set the active lab/overhead rates, retiring the previous set so
    exactly one rate set prices actual roll-ups at any time."""
    code = clean_code(code, "cost rates code")
    require_non_negative(lab_reading_cents, "lab reading cost")
    if not 0 <= overhead_bp <= 10_000:
        raise ValidationError(f"overhead must be 0-100%, got {overhead_bp} bp")
    with store.audited(actor, "set_rates", "cost_rates", code) as entry:
        entry.detail = f"lab={lab_reading_cents}c overhead={overhead_bp}bp"
        store.conn.execute("UPDATE cost_rates SET status = 'retired' WHERE status = 'active'")
        store.insert_unique(
            "INSERT INTO cost_rates (code, lab_reading_cents, overhead_bp, "
            "created_at) VALUES (?, ?, ?, ?)",
            (code, lab_reading_cents, overhead_bp, utc_now()),
            "cost rates",
            code,
        )
    return active_cost_rates(store)


def active_cost_rates(store: Store) -> dict[str, Any]:
    """The active rates, or zeros when none were ever set: roll-ups then
    report lab and overhead as zero rather than inventing a rate."""
    row = store.one("SELECT * FROM cost_rates WHERE status = 'active' ORDER BY id DESC LIMIT 1")
    if row is None:
        return {"code": None, "lab_reading_cents": 0, "overhead_bp": 0}
    return row
