"""Recall scope and mock-recall drills: forward trace from a lot,
heat or charge material lot to the customers who received castings
from it, reconciling shipped, stocked, quarantined and unaccounted
quantities against what was made.

Every figure is counted from recorded rows; a quantity that cannot
be accounted for is reported as unaccounted, never assumed scrapped."""

from typing import Any

from meltmark import specs
from meltmark.errors import NotFoundError
from meltmark.store import Store


def _lots_where(store: Store, clause: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
    return store.rows(
        "SELECT l.id, l.code, l.quantity_good, l.quantity_scrap, l.status, "
        "o.code AS order_code, o.part_number, o.revision, "
        "c.code AS customer_code, h.code AS heat_code "
        "FROM lots l JOIN orders o ON o.id = l.order_id "
        "JOIN customers c ON c.id = o.customer_id "
        f"LEFT JOIN heats h ON h.id = l.heat_id WHERE {clause} ORDER BY l.code",
        params,
    )


def _shipments_for_lots(store: Store, lot_ids: list[int]) -> list[dict[str, Any]]:
    if not lot_ids:
        return []
    marks = ", ".join("?" for _ in lot_ids)
    return store.rows(
        "SELECT s.code AS shipment_code, s.status, s.dispatched_at, "
        "cu.code AS customer_code, l.code AS lot_code, sl.quantity "
        "FROM shipment_lines sl JOIN shipments s ON s.id = sl.shipment_id "
        "JOIN customers cu ON cu.id = s.customer_id "
        f"JOIN lots l ON l.id = sl.lot_id WHERE sl.lot_id IN ({marks}) "
        "ORDER BY s.code, l.code",
        tuple(lot_ids),
    )


def _stock_for_lots(store: Store, lot_ids: list[int]) -> list[dict[str, Any]]:
    if not lot_ids:
        return []
    marks = ", ".join("?" for _ in lot_ids)
    return store.rows(
        "SELECT f.code AS stock_code, l.code AS lot_code, b.code AS bin_code, "
        "f.quantity, f.status FROM finished_stock f "
        "JOIN lots l ON l.id = f.lot_id "
        f"JOIN warehouse_bins b ON b.id = f.bin_id WHERE f.lot_id IN ({marks}) "
        "ORDER BY f.code",
        tuple(lot_ids),
    )


def _reconcile(
    lots: list[dict[str, Any]],
    shipments: list[dict[str, Any]],
    stock: list[dict[str, Any]],
) -> dict[str, Any]:
    made = sum(int(lot["quantity_good"]) for lot in lots)
    shipped = sum(int(line["quantity"]) for line in shipments if line["status"] != "draft")
    stocked = sum(int(row["quantity"]) for row in stock if row["status"] == "available")
    quarantined = sum(int(row["quantity"]) for row in stock if row["status"] == "quarantined")
    return {
        "quantity_made": made,
        "quantity_shipped": shipped,
        "quantity_stocked": stocked,
        "quantity_quarantined": quarantined,
        "quantity_unaccounted": made - shipped - stocked - quarantined,
        "affected_customers": sorted({line["customer_code"] for line in shipments}),
    }


def recall_scope(store: Store, scope_kind: str, scope_ref: str) -> dict[str, Any]:
    """Everything a recall of this lot, heat or material lot touches:
    lots made, shipments and customers reached, stock still held, and
    the quantity reconciliation a drill is judged on."""
    kind = specs.check_member(scope_kind, specs.RECALL_SCOPES, "recall scope")
    ref = scope_ref.strip()
    if kind == "lot":
        lots = _lots_where(store, "l.code = ?", (ref,))
    elif kind == "heat":
        lots = _lots_where(store, "h.code = ?", (ref,))
    else:
        lots = _lots_where(
            store,
            "l.heat_id IN (SELECT heat_id FROM material_consumptions mc "
            "JOIN material_lots ml ON ml.id = mc.lot_id WHERE ml.code = ?)",
            (ref,),
        )
    if not lots:
        raise NotFoundError(f"no lots found for {kind} {ref}")
    lot_ids = [int(lot["id"]) for lot in lots]
    shipments = _shipments_for_lots(store, lot_ids)
    stock = _stock_for_lots(store, lot_ids)
    returns = store.rows(
        "SELECT r.code AS return_code, r.status, rl.quantity, rl.disposition, "
        "l.code AS lot_code FROM return_lines rl "
        "JOIN customer_returns r ON r.id = rl.return_id "
        "JOIN shipment_lines sl ON sl.id = rl.shipment_line_id "
        f"JOIN lots l ON l.id = sl.lot_id WHERE sl.lot_id IN ({', '.join('?' for _ in lot_ids)}) "
        "ORDER BY r.code",
        tuple(lot_ids),
    )
    return {
        "scope_kind": kind,
        "scope_ref": ref,
        "lots": [{key: lot[key] for key in lot if key != "id"} for lot in lots],
        "shipments": shipments,
        "finished_stock": stock,
        "returns": returns,
        "reconciliation": _reconcile(lots, shipments, stock),
    }
