"""Shipments of finished castings to a customer.

Only QC-accepted quantities ship: the lot must have completed its route,
carry an accepted inspection, have no open nonconformance, and still hold
unshipped good castings. Weights are exact grams — castings at the
order's snapshotted unit weight plus packing — so a shipment's gross
weight is arithmetic, not an estimate."""

from typing import Any

from meltmark import customers, lots, specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, parse_moment, require_non_negative, require_positive

_SELECT = (
    "SELECT s.*, c.code AS customer_code FROM shipments s JOIN customers c ON c.id = s.customer_id "
)


def shippable_quantity(store: Store, lot_id: int) -> int:
    """Good castings of a lot not already on a live shipment."""
    row = store.aggregate(
        "SELECT l.quantity_good - COALESCE((SELECT SUM(sl.quantity) FROM shipment_lines sl "
        "JOIN shipments s ON s.id = sl.shipment_id "
        "WHERE sl.lot_id = l.id AND s.status != 'cancelled'), 0) AS free "
        "FROM lots l WHERE l.id = ?",
        (lot_id,),
    )
    return int(row["free"])


def qc_accepted(store: Store, lot_id: int) -> bool:
    row = store.aggregate(
        "SELECT EXISTS(SELECT 1 FROM inspections WHERE lot_id = ? AND status = 'accepted') "
        "AS accepted, EXISTS(SELECT 1 FROM nonconformances WHERE lot_id = ? "
        "AND status = 'open') AS open_ncr",
        (lot_id, lot_id),
    )
    return bool(row["accepted"]) and not row["open_ncr"]


def create_shipment(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    carrier: str = "",
    reference: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "shipment code")
    with store.mutation(actor) as who:
        customer = customers.get_customer(store, customer_code)
        store.insert_unique(
            "INSERT INTO shipments (code, customer_id, carrier, reference, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (code, customer["id"], carrier.strip(), reference.strip(), utc_now()),
            "shipment",
            code,
        )
        store.audit(who, "create", "shipment", code, f"customer={customer['code']}")
    return get_shipment(store, code)


def add_shipment_line(
    store: Store,
    actor: str | None,
    code: str,
    lot_code: str,
    quantity: int,
    packing_g: int = 0,
) -> dict[str, Any]:
    require_positive(quantity, "shipped quantity")
    require_non_negative(packing_g, "packing mass")
    with store.mutation(actor) as who:
        shipment = _shipment_row(store, code)
        if shipment["status"] != "draft":
            raise ConflictError(
                f"shipment {shipment['code']} is {shipment['status']}; lines frozen"
            )
        lot = lots.get_lot(store, lot_code)
        order = store.one_or_raise(
            "SELECT o.*, c.code AS customer_code FROM orders o "
            "JOIN customers c ON c.id = o.customer_id WHERE o.id = ?",
            (lot["order_id"],),
            "order",
            lot["order_code"],
        )
        if order["customer_code"] != shipment["customer_code"]:
            raise ConflictError(
                f"lot {lot['code']} belongs to {order['customer_code']}, "
                f"shipment {shipment['code']} is for {shipment['customer_code']}"
            )
        if lot["status"] != "completed":
            raise ConflictError(f"lot {lot['code']} is {lot['status']}; route not complete")
        if not qc_accepted(store, int(lot["id"])):
            raise ConflictError(
                f"lot {lot['code']} is not QC-accepted "
                "(needs an accepted inspection and no open nonconformance)"
            )
        free = shippable_quantity(store, int(lot["id"]))
        if quantity > free:
            raise ConflictError(f"lot {lot['code']} has {free} shippable castings, not {quantity}")
        store.insert_unique(
            "INSERT INTO shipment_lines (shipment_id, lot_id, order_id, quantity, "
            "unit_weight_g, packing_g) VALUES (?, ?, ?, ?, ?, ?)",
            (
                shipment["id"],
                lot["id"],
                order["id"],
                quantity,
                order["casting_weight_g"],
                packing_g,
            ),
            "shipment line",
            lot["code"],
        )
        store.audit(
            who, "add_line", "shipment", shipment["code"], f"{quantity} x lot {lot['code']}"
        )
    return get_shipment(store, code)


def _shipment_row(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "shipment code")
    return store.one_or_raise(_SELECT + "WHERE s.code = ?", (cleaned,), "shipment", cleaned)


def shipment_lines(store: Store, shipment_id: int) -> list[dict[str, Any]]:
    lines = store.rows(
        "SELECT sl.*, l.code AS lot_code, o.code AS order_code, o.part_number, "
        "o.unit_price_cents FROM shipment_lines sl JOIN lots l ON l.id = sl.lot_id "
        "JOIN orders o ON o.id = sl.order_id WHERE sl.shipment_id = ? ORDER BY sl.id",
        (shipment_id,),
    )
    for line in lines:
        line["castings_g"] = int(line["quantity"]) * int(line["unit_weight_g"])
        line["gross_g"] = line["castings_g"] + int(line["packing_g"])
        line["value_cents"] = int(line["quantity"]) * int(line["unit_price_cents"])
    return lines


def get_shipment(store: Store, code: str) -> dict[str, Any]:
    shipment = _shipment_row(store, code)
    shipment["lines"] = shipment_lines(store, int(shipment["id"]))
    totals = store.aggregate(
        "SELECT COALESCE(SUM(sl.quantity), 0) AS quantity, "
        "COALESCE(SUM(sl.quantity * sl.unit_weight_g), 0) AS castings_g, "
        "COALESCE(SUM(sl.packing_g), 0) AS packing_g, "
        "COALESCE(SUM(sl.quantity * o.unit_price_cents), 0) AS value_cents "
        "FROM shipment_lines sl JOIN orders o ON o.id = sl.order_id "
        "WHERE sl.shipment_id = ?",
        (shipment["id"],),
    )
    shipment.update(totals)
    shipment["gross_g"] = int(totals["castings_g"]) + int(totals["packing_g"])
    shipment["allowed_transitions"] = list(specs.SHIPMENT_TRANSITIONS[shipment["status"]])
    return shipment


def list_shipments(
    store: Store, status: str | None = None, customer_code: str | None = None
) -> list[dict[str, Any]]:
    wanted = specs.check_member(status, specs.SHIPMENT_STATUSES, "status") if status else None
    customer = clean_code(customer_code, "customer code") if customer_code else None
    return store.rows(
        "SELECT s.*, c.code AS customer_code, COUNT(sl.id) AS lines, "
        "COALESCE(SUM(sl.quantity), 0) AS quantity, "
        "COALESCE(SUM(sl.quantity * sl.unit_weight_g + sl.packing_g), 0) AS gross_g "
        "FROM shipments s JOIN customers c ON c.id = s.customer_id "
        "LEFT JOIN shipment_lines sl ON sl.shipment_id = s.id "
        "WHERE (? IS NULL OR s.status = ?) AND (? IS NULL OR c.code = ?) "
        "GROUP BY s.id ORDER BY s.code",
        (wanted, wanted, customer, customer),
    )


def _move_shipment(
    store: Store, actor: str | None, code: str, target: str, at: str | None
) -> dict[str, Any]:
    stamp = at or utc_now()
    parse_moment(stamp, "shipment time")
    with store.mutation(actor) as who:
        shipment = get_shipment(store, code)
        specs.check_transition(
            "shipment", shipment["code"], shipment["status"], target, specs.SHIPMENT_TRANSITIONS
        )
        if target == "dispatched" and not shipment["lines"]:
            raise ConflictError(f"shipment {shipment['code']} has no lines to dispatch")
        column = {"dispatched": "dispatched_at", "delivered": "delivered_at"}.get(target)
        if column:
            store.conn.execute(
                f"UPDATE shipments SET status = ?, {column} = ? WHERE id = ?",
                (target, stamp, shipment["id"]),
            )
        else:
            store.conn.execute(
                "UPDATE shipments SET status = ? WHERE id = ?", (target, shipment["id"])
            )
        store.audit(who, target, "shipment", shipment["code"], stamp)
    return get_shipment(store, code)


def dispatch_shipment(
    store: Store, actor: str | None, code: str, at: str | None = None
) -> dict[str, Any]:
    return _move_shipment(store, actor, code, "dispatched", at)


def deliver_shipment(
    store: Store, actor: str | None, code: str, at: str | None = None
) -> dict[str, Any]:
    return _move_shipment(store, actor, code, "delivered", at)


def cancel_shipment(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    return _move_shipment(store, actor, code, "cancelled", None)
