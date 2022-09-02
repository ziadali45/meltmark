"""Goods receipt against purchase-order lines.

Each receipt creates one charge-material lot at the line's price, linked
to the supplier and the line, so stock on the floor traces back to the
order that bought it. Partial receipts accumulate on the line; receiving
more than ordered is refused rather than quietly inflating stock.
Ferroalloys are bought on chemistry, so a ferroalloy receipt needs a
certificate reference and at least one certified element."""

from typing import Any

from meltmark import materials, purchasing
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, parse_moment, require_positive

_RECEIPT_SELECT = (
    "SELECT g.*, po.code AS purchase_order_code, l.line_no, l.kind, "
    "m.code AS material_lot_code, s.code AS supplier_code FROM goods_receipts g "
    "JOIN po_lines l ON l.id = g.po_line_id "
    "JOIN purchase_orders po ON po.id = l.po_id "
    "JOIN material_lots m ON m.id = g.material_lot_id "
    "JOIN suppliers s ON s.id = po.supplier_id "
)


def receive_goods(
    store: Store,
    actor: str | None,
    code: str,
    purchase_order_code: str,
    line_no: int,
    lot_code: str,
    mass_g: int,
    cert_ref: str = "",
    chemistry_bp: dict[str, int] | None = None,
    reorder_g: int = 0,
    at: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "goods receipt code")
    require_positive(mass_g, "received mass")
    require_positive(line_no, "line number")
    stamp = at or utc_now()
    parse_moment(stamp, "received at")
    with store.mutation(actor) as who:
        order = purchasing.get_purchase_order(store, purchase_order_code)
        if order["status"] not in ("sent", "partially_received"):
            raise ConflictError(
                f"purchase order {order['code']} is {order['status']}; nothing to receive"
            )
        line = next((row for row in order["lines"] if row["line_no"] == line_no), None)
        if line is None:
            raise ValidationError(f"purchase order {order['code']} has no line {line_no}")
        if mass_g > int(line["outstanding_g"]):
            raise ConflictError(
                f"line {line_no} has {line['outstanding_g']} g outstanding, "
                f"cannot receive {mass_g} g"
            )
        if line["kind"] == "ferroalloy":
            if not cert_ref.strip():
                raise ValidationError("ferroalloy receipt needs a chemistry certificate reference")
            if not chemistry_bp:
                raise ValidationError("ferroalloy receipt needs certified chemistry")
        lot = materials.create_lot(
            store,
            who,
            lot_code,
            line["kind"],
            order["supplier_name"],
            mass_g,
            cost_cents_per_kg=int(line["unit_cost_cents_per_kg"]),
            grade=line["grade"],
            alloy_code=line["alloy_code"],
            reorder_g=reorder_g,
            received_at=stamp,
            chemistry_bp=chemistry_bp,
            supplier_id=int(order["supplier_id"]),
            cert_ref=cert_ref,
        )
        store.insert_unique(
            "INSERT INTO goods_receipts (code, po_line_id, material_lot_id, mass_g, "
            "cert_ref, received_at, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (code, line["id"], lot["id"], mass_g, cert_ref.strip(), stamp, who, utc_now()),
            "goods receipt",
            code,
        )
        store.conn.execute(
            "UPDATE po_lines SET received_g = received_g + ? WHERE id = ?", (mass_g, line["id"])
        )
        refreshed = purchasing.get_purchase_order(store, order["code"])
        fully = all(int(row["outstanding_g"]) == 0 for row in refreshed["lines"])
        new_status = "received" if fully else "partially_received"
        store.conn.execute(
            "UPDATE purchase_orders SET status = ? WHERE id = ?", (new_status, order["id"])
        )
        store.audit(
            who,
            "receive",
            "purchase_order",
            order["code"],
            f"line {line_no} {mass_g}g lot {lot['code']}",
        )
    receipt = get_receipt(store, code)
    receipt["purchase_order_status"] = new_status
    return receipt


def get_receipt(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "goods receipt code")
    return store.one_or_raise(
        _RECEIPT_SELECT + "WHERE g.code = ?", (cleaned,), "goods receipt", cleaned
    )


def list_receipts(store: Store, purchase_order_code: str | None = None) -> list[dict[str, Any]]:
    wanted = clean_code(purchase_order_code, "purchase order code") if purchase_order_code else None
    return store.rows(
        _RECEIPT_SELECT + "WHERE (? IS NULL OR po.code = ?) ORDER BY g.received_at, g.id",
        (wanted, wanted),
    )
