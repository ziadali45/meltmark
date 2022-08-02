"""Charge-material inventory: lots of ingot, scrap, returns and ferroalloys.

A lot is received once with its supplier, grade, chemistry and unit cost;
heats then consume it (see charge_from_stock) and every gram is accounted
for: received = remaining + consumed + adjusted away. Mass is integer
grams and cost integer cents per kilogram, so a lot's value in milli-cents
is exact and whole cents are only reported with their remainder."""

from typing import Any

from meltmark import alloys, specs
from meltmark.errors import ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    code_filter,
    parse_moment,
    require_non_negative,
    require_positive,
)

_SELECT = (
    "SELECT m.*, a.code AS alloy_code FROM material_lots m LEFT JOIN alloys a ON a.id = m.alloy_id "
)


def _decorate(row: dict[str, Any]) -> dict[str, Any]:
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
) -> dict[str, Any]:
    """Receive one material lot. Chemistry is the supplier certificate in
    basis points per element; it is stored as declared, never normalised."""
    code = clean_code(code, "material lot code")
    kind = specs.check_member(kind, specs.MATERIAL_KINDS, "material kind")
    supplier = clean_text(supplier, "supplier")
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
    with store.mutation(actor) as who:
        alloy_id = alloys.require_alloy(store, alloy_code)["id"] if alloy_code else None
        lot_id = store.insert_unique(
            "INSERT INTO material_lots (code, kind, supplier, grade, alloy_id, "
            "received_g, remaining_g, cost_cents_per_kg, reorder_g, received_at, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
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
            ),
            "material lot",
            code,
        )
        for element, bp in sorted(chemistry.items()):
            store.conn.execute(
                "INSERT INTO material_chemistry (lot_id, element, bp) VALUES (?, ?, ?)",
                (lot_id, element, bp),
            )
        store.audit(who, "receive", "material_lot", code, f"{kind} {received_g}g {supplier}")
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
    return _decorate(row)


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
    return [_decorate(row) for row in rows]
