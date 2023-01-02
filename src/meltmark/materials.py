"""Charge-material inventory: lots of ingot, scrap, returns and ferroalloys.

A lot is received once with its supplier, grade, chemistry and unit cost;
heats then consume it (see charge_from_stock) and every gram is accounted
for: received = remaining + consumed + adjusted away. Mass is integer
grams and cost integer cents per kilogram, so a lot's value in milli-cents
is exact and whole cents are only reported with their remainder."""

from typing import Any

from meltmark import alloys, heats, specs, units
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    code_filter,
    parse_moment,
    require_non_negative,
    require_positive,
)

_SELECT = (
    "SELECT m.*, a.code AS alloy_code, s.code AS supplier_code FROM material_lots m "
    "LEFT JOIN alloys a ON a.id = m.alloy_id LEFT JOIN suppliers s ON s.id = m.supplier_id "
)


def _with_stock_valuation(row: dict[str, Any]) -> dict[str, Any]:
    # remaining_g * cents_per_kg is milli-cents; never round it away.
    value_mc = int(row["remaining_g"]) * int(row["cost_cents_per_kg"])
    row["value_cents"] = value_mc // 1000
    row["value_remainder_milli_cents"] = value_mc % 1000
    row["consumed_g"] = int(row["received_g"]) - int(row["remaining_g"])
    row["low_stock"] = int(row["remaining_g"]) <= int(row["reorder_g"])
    return row


def create_lot(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    supplier: str,
    received_g: int,
    cost_cents_per_kg: int = 0,
    grade: str = "",
    alloy_code: str | None = None,
    reorder_g: int = 0,
    received_at: str | None = None,
    chemistry_bp: dict[str, int] | None = None,
    supplier_id: int | None = None,
    cert_ref: str = "",
) -> dict[str, Any]:
    """Receive one material lot. Chemistry is the supplier certificate in
    basis points per element; it is stored as declared, never normalised."""
    code = clean_code(code, "material lot code")
    kind = specs.check_member(kind, specs.MATERIAL_KINDS, "material kind")
    supplier = units.clean_text(supplier, "supplier")
    require_positive(received_g, "received mass")
    require_non_negative(cost_cents_per_kg, "cost per kg")
    require_non_negative(reorder_g, "reorder level")
    stamp = received_at or utc_now()
    parse_moment(stamp, "received at")
    chemistry = {}
    for element, bp in (chemistry_bp or {}).items():
        if not (0 <= bp <= 10_000):
            raise ValidationError(f"chemistry for {element} must be 0..100%, got {bp} bp")
        chemistry[specs.check_element(element)] = bp
    with store.audited(actor, "receive", "material_lot", code) as entry:
        alloy_id = alloys.require_alloy(store, alloy_code)["id"] if alloy_code else None
        lot_id = store.insert_unique(
            "INSERT INTO material_lots (code, kind, supplier, grade, alloy_id, "
            "received_g, remaining_g, cost_cents_per_kg, reorder_g, received_at, "
            "created_at, supplier_id, cert_ref) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                kind,
                supplier,
                grade.strip(),
                alloy_id,
                received_g,
                received_g,
                cost_cents_per_kg,
                reorder_g,
                stamp,
                utc_now(),
                supplier_id,
                cert_ref.strip(),
            ),
            "material lot",
            code,
        )
        for element, bp in sorted(chemistry.items()):
            store.conn.execute(
                "INSERT INTO material_chemistry (lot_id, element, bp) VALUES (?, ?, ?)",
                (lot_id, element, bp),
            )
        entry.detail = f"{kind} {received_g}g {supplier}"
    return get_lot(store, code)


def get_lot(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "material lot code")
    row = store.one_or_raise(_SELECT + "WHERE m.code = ?", (code,), "material lot", code)
    row["chemistry"] = store.rows(
        "SELECT element, bp FROM material_chemistry WHERE lot_id = ? ORDER BY element",
        (row["id"],),
    )
    row["consumptions"] = store.rows(
        "SELECT h.code AS heat_code, c.mass_g, c.mode, c.created_at "
        "FROM material_consumptions c JOIN heats h ON h.id = c.heat_id "
        "WHERE c.lot_id = ? ORDER BY c.id",
        (row["id"],),
    )
    return _with_stock_valuation(row)


def list_lots(
    store: Store,
    kind: str | None = None,
    alloy_code: str | None = None,
    low_only: bool = False,
) -> list[dict[str, Any]]:
    rows = store.filtered(
        _SELECT,
        [
            specs.member_filter("m.kind = ?", kind, specs.MATERIAL_KINDS, "material kind"),
            code_filter("a.code = ?", alloy_code, "alloy code"),
            ("m.remaining_g <= m.reorder_g AND ? = 1", 1 if low_only else None),
        ],
        "m.received_at, m.id",
    )
    return [_with_stock_valuation(row) for row in rows]


def _charge_candidates(
    store: Store,
    heat: dict[str, Any],
    mass_g: int,
    wanted: str | None,
    lot_code: str | None,
) -> tuple[list[dict[str, Any]], str]:
    """Lots a charge may draw from, checked whole before any decrement:
    one named lot, or FIFO stock of the kind tied to no alloy or this
    heat's alloy. Insufficient stock fails with nothing written."""
    if lot_code is not None:
        lots = [get_lot(store, lot_code)]
        if wanted is not None and lots[0]["kind"] != wanted:
            raise ConflictError(f"lot {lots[0]['code']} is {lots[0]['kind']}, not {wanted}")
        mode = "specified"
    else:
        lots = [
            row
            for row in list_lots(store, kind=wanted)
            if row["remaining_g"] > 0 and row["alloy_id"] in (None, heat["alloy_id"])
        ]
        mode = "fifo"
    for lot in lots:
        if lot["alloy_id"] is not None and lot["alloy_id"] != heat["alloy_id"]:
            raise ConflictError(
                f"lot {lot['code']} is tied to alloy {lot['alloy_code']}, "
                f"heat {heat['code']} is {heat['alloy_code']}"
            )
    available = sum(int(lot["remaining_g"]) for lot in lots)
    if available < mass_g:
        scope = f"lot {lots[0]['code']}" if lot_code else f"{wanted} stock"
        raise ConflictError(f"insufficient {scope}: {available} g available, {mass_g} g requested")
    return lots, mode


def _draw_lot(
    store: Store, heat: dict[str, Any], lot: dict[str, Any], take: int, mode: str
) -> None:
    """Draw one lot into a heat: decrement stock, record the consumption
    and add the charge line at that lot's own cost."""
    charge_kind = specs.MATERIAL_CHARGE_KIND.get(lot["kind"], lot["kind"])
    store.conn.execute(
        "UPDATE material_lots SET remaining_g = remaining_g - ? WHERE id = ?",
        (take, lot["id"]),
    )
    store.conn.execute(
        "INSERT INTO material_consumptions (lot_id, heat_id, mass_g, mode, "
        "created_at) VALUES (?, ?, ?, ?, ?)",
        (lot["id"], heat["id"], take, mode, utc_now()),
    )
    store.conn.execute(
        "INSERT INTO charge_lines (heat_id, kind, description, mass_g, "
        "cost_cents_per_kg, material_lot_id) VALUES (?, ?, ?, ?, ?, ?)",
        (
            heat["id"],
            charge_kind,
            f"{lot['code']} {lot['grade']}".strip(),
            take,
            lot["cost_cents_per_kg"],
            lot["id"],
        ),
    )


def charge_from_stock(
    store: Store,
    actor: str | None,
    heat_code: str,
    mass_g: int,
    kind: str | None = None,
    lot_code: str | None = None,
) -> dict[str, Any]:
    """Charge a planned heat from stock, oldest lot first (FIFO) or from one
    named lot. The whole draw is checked before any lot is decremented:
    insufficient stock, a full furnace, or a lot tied to another alloy all
    fail loudly with nothing written. Each lot drawn becomes its own charge
    line at that lot's cost, so heat cost stays exact per lot."""
    require_positive(mass_g, "charge mass")
    if lot_code is None and kind is None:
        raise ValidationError("name a material kind for FIFO or a lot code to draw from")
    wanted = specs.check_member(kind, specs.MATERIAL_KINDS, "material kind") if kind else None
    drawn: list[dict[str, Any]] = []
    with store.audited(actor, "charge_from_stock", "heat", heat_code) as entry:
        heat = heats.get_heat(store, heat_code)
        entry.code = heat["code"]
        if heat["status"] != "planned":
            raise ConflictError(f"heat {heat['code']} is {heat['status']}; charge is closed")
        if heat["charge_mass_g"] + mass_g > heat["capacity_g"]:
            raise ConflictError(
                f"charge would total {heat['charge_mass_g'] + mass_g} g, over furnace "
                f"{heat['furnace_code']} capacity {heat['capacity_g']} g"
            )
        lots, mode = _charge_candidates(store, heat, mass_g, wanted, lot_code)
        left = mass_g
        for lot in lots:
            if left == 0:
                break
            take = min(left, int(lot["remaining_g"]))
            if take == 0:
                continue
            _draw_lot(store, heat, lot, take, mode)
            drawn.append({"lot_code": lot["code"], "mass_g": take, "mode": mode})
            left -= take
        entry.detail = f"{mass_g}g {mode} {len(drawn)} lots"
    result = heats.get_heat(store, heat_code)
    result["stock_consumptions"] = drawn
    return result


def adjust_lot(
    store: Store, actor: str | None, code: str, delta_g: int, reason: str
) -> dict[str, Any]:
    """Correct a lot after a stocktake: positive delta is stock found (it
    raises received too, so the mass balance still closes), negative delta
    is write-off or shrinkage. The reason is required and audited; an
    adjustment may never drive remaining below zero."""
    if delta_g == 0:
        raise ValidationError("adjustment must not be zero")
    reason = units.clean_text(reason, "adjustment reason")
    with store.audited(actor, "adjust", "material_lot", code) as entry:
        lot = get_lot(store, code)
        entry.code = lot["code"]
        entry.detail = f"{delta_g}g {reason}"
        if int(lot["remaining_g"]) + delta_g < 0:
            raise ConflictError(
                f"adjusting lot {lot['code']} by {delta_g} g would leave "
                f"{int(lot['remaining_g']) + delta_g} g"
            )
        store.conn.execute(
            "UPDATE material_lots SET remaining_g = remaining_g + ?, "
            "received_g = received_g + ? WHERE id = ?",
            (delta_g, max(delta_g, 0), lot["id"]),
        )
        store.conn.execute(
            "INSERT INTO material_adjustments (lot_id, delta_g, reason, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (lot["id"], delta_g, reason, entry.actor, utc_now()),
        )
    return get_lot(store, code)


def stock_report(store: Store) -> dict[str, Any]:
    """Stock position by kind with exact valuation, plus every lot at or
    below its reorder level. Aggregation is one grouped SQL query."""
    by_kind = store.rows(
        "SELECT kind, COUNT(*) AS lots, SUM(received_g) AS received_g, "
        "SUM(remaining_g) AS remaining_g, "
        "SUM(remaining_g * cost_cents_per_kg) AS value_milli_cents "
        "FROM material_lots GROUP BY kind ORDER BY kind"
    )
    total_mc = 0
    for row in by_kind:
        total_mc += int(row["value_milli_cents"])
        row["value_cents"] = int(row["value_milli_cents"]) // 1000
        row["value_remainder_milli_cents"] = int(row["value_milli_cents"]) % 1000
    return {
        "by_kind": by_kind,
        "total_value_cents": total_mc // 1000,
        "total_value_remainder_milli_cents": total_mc % 1000,
        "low_stock": list_lots(store, low_only=True),
    }
