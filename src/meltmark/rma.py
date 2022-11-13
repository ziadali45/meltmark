"""Customer returns (RMA): authorisation against a shipment, receipt,
line inspection and disposition, with credit-note linkage.

Quantities can never exceed what was shipped minus what earlier returns
already claimed, re-read inside the transaction. A credit disposition
issues a credit note for the received quantity at the order unit price,
linked to the return and, when given, the invoice."""

from typing import Any

from meltmark import credit_notes, invoices, shipments, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, code_filter, require_positive


def _already_returned(store: Store, shipment_line_id: int) -> int:
    row = store.aggregate(
        "SELECT COALESCE(SUM(rl.quantity), 0) AS q FROM return_lines rl "
        "JOIN customer_returns r ON r.id = rl.return_id "
        "WHERE rl.shipment_line_id = ? AND r.status != 'rejected'",
        (shipment_line_id,),
    )
    return int(row["q"])


def authorise_return(
    store: Store,
    actor: str | None,
    code: str,
    shipment_code: str,
    lines: dict[str, int],
    reason_code: str,
    invoice_code: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Authorise a return of named lots (lot code -> quantity) from one
    dispatched or delivered shipment."""
    code = clean_code(code, "return code")
    reason_code = specs.check_member(reason_code, specs.REASON_CODES, "reason code")
    if not lines:
        raise ValidationError("a return must name at least one lot")
    for quantity in lines.values():
        require_positive(quantity, "return quantity")
    with store.audited(actor, "authorise", "customer_return", code) as entry:
        shipment = shipments.get_shipment(store, shipment_code)
        if shipment["status"] not in ("dispatched", "delivered"):
            raise ConflictError(
                f"shipment {shipment['code']} is {shipment['status']}; "
                "returns need a dispatched shipment"
            )
        invoice_id = None
        if invoice_code:
            invoice = invoices.get_invoice(store, invoice_code)
            if invoice["shipment_id"] != shipment["id"]:
                raise ConflictError(
                    f"invoice {invoice['code']} is not for shipment {shipment['code']}"
                )
            invoice_id = int(invoice["id"])
        by_lot = {line["lot_code"]: line for line in shipment["lines"]}
        resolved: list[tuple[dict[str, Any], int]] = []
        for lot_code, quantity in lines.items():
            line = by_lot.get(clean_code(lot_code, "lot code"))
            if line is None:
                raise ValidationError(f"lot {lot_code} was not on shipment {shipment['code']}")
            claimed = _already_returned(store, int(line["id"]))
            if quantity > int(line["quantity"]) - claimed:
                raise ConflictError(
                    f"lot {line['lot_code']} shipped {line['quantity']}, "
                    f"{claimed} already claimed by returns; cannot return {quantity}"
                )
            resolved.append((line, quantity))
        entry.detail = f"shipment={shipment['code']} reason={reason_code}"
        return_id = store.insert_unique(
            "INSERT INTO customer_returns (code, customer_id, shipment_id, invoice_id, "
            "reason_code, notes, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                shipment["customer_id"],
                shipment["id"],
                invoice_id,
                reason_code,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "customer return",
            code,
        )
        for line, quantity in resolved:
            store.conn.execute(
                "INSERT INTO return_lines (return_id, shipment_line_id, quantity) VALUES (?, ?, ?)",
                (return_id, line["id"], quantity),
            )
    return get_return(store, code)


def get_return(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "return code")
    row = store.one_or_raise(
        "SELECT r.*, c.code AS customer_code, s.code AS shipment_code, "
        "i.code AS invoice_code FROM customer_returns r "
        "JOIN customers c ON c.id = r.customer_id "
        "JOIN shipments s ON s.id = r.shipment_id "
        "LEFT JOIN invoices i ON i.id = r.invoice_id WHERE r.code = ?",
        (code,),
        "customer return",
        code,
    )
    row["lines"] = store.rows(
        "SELECT rl.*, l.code AS lot_code, o.code AS order_code, "
        "o.unit_price_cents, a.code AS alloy_code, cn.code AS credit_note_code "
        "FROM return_lines rl JOIN shipment_lines sl ON sl.id = rl.shipment_line_id "
        "JOIN lots l ON l.id = sl.lot_id JOIN orders o ON o.id = sl.order_id "
        "JOIN alloys a ON a.id = o.alloy_id "
        "LEFT JOIN credit_notes cn ON cn.id = rl.credit_note_id "
        "WHERE rl.return_id = ? ORDER BY rl.id",
        (row["id"],),
    )
    row["authorised_quantity"] = sum(int(line["quantity"]) for line in row["lines"])
    row["received_quantity"] = sum(int(line["received_quantity"] or 0) for line in row["lines"])
    return row


def list_returns(
    store: Store, status: str | None = None, customer_code: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT r.code, r.status, r.reason_code, r.created_at, "
        "c.code AS customer_code, s.code AS shipment_code, "
        "COALESCE(SUM(rl.quantity), 0) AS quantity FROM customer_returns r "
        "JOIN customers c ON c.id = r.customer_id "
        "JOIN shipments s ON s.id = r.shipment_id "
        "LEFT JOIN return_lines rl ON rl.return_id = r.id",
        [
            specs.member_filter("r.status = ?", status, specs.RMA_STATUSES, "status"),
            code_filter("c.code = ?", customer_code, "customer code"),
        ],
        "r.code",
        group_by="r.id",
    )


def receive_return(
    store: Store, actor: str | None, code: str, received: dict[str, int]
) -> dict[str, Any]:
    """Record what actually arrived, lot by lot. Received quantities may
    be short of authorised but never over; unlisted lots count as zero."""
    for quantity in received.values():
        if quantity < 0:
            raise ValidationError("received quantity must not be negative")
    with store.audited(actor, "receive", "customer_return", code) as entry:
        ret = get_return(store, code)
        if ret["status"] != "authorised":
            raise ConflictError(f"return {ret['code']} is {ret['status']}; cannot receive")
        by_lot = {line["lot_code"]: line for line in ret["lines"]}
        for lot_code, quantity in received.items():
            line = by_lot.get(clean_code(lot_code, "lot code"))
            if line is None:
                raise ValidationError(f"lot {lot_code} is not on return {ret['code']}")
            if quantity > int(line["quantity"]):
                raise ConflictError(
                    f"lot {line['lot_code']} authorised {line['quantity']}, "
                    f"cannot receive {quantity}"
                )
        entry.code = ret["code"]
        entry.detail = f"received={sum(received.values())}"
        for line in ret["lines"]:
            store.conn.execute(
                "UPDATE return_lines SET received_quantity = ? WHERE id = ?",
                (received.get(line["lot_code"], 0), line["id"]),
            )
        store.conn.execute(
            "UPDATE customer_returns SET status = 'received', received_at = ? WHERE id = ?",
            (utc_now(), ret["id"]),
        )
    return get_return(store, code)


def set_disposition(
    store: Store,
    actor: str | None,
    code: str,
    lot_code: str,
    disposition: str,
    credit_note_code: str | None = None,
) -> dict[str, Any]:
    """Disposition one received line after inspection. A credit
    disposition issues its credit note in the same transaction for the
    received quantity at the order unit price."""
    disposition = specs.check_member(disposition, specs.RMA_DISPOSITIONS, "disposition")
    if disposition == "pending":
        raise ValidationError("disposition must decide the line, not leave it pending")
    if disposition == "credit" and not credit_note_code:
        raise ValidationError("a credit disposition needs a credit note code")
    with store.audited(actor, "disposition", "customer_return", code) as entry:
        ret = get_return(store, code)
        if ret["status"] not in ("received", "inspected"):
            raise ConflictError(
                f"return {ret['code']} is {ret['status']}; disposition needs receipt first"
            )
        line = next(
            (row for row in ret["lines"] if row["lot_code"] == clean_code(lot_code, "lot code")),
            None,
        )
        if line is None:
            raise ValidationError(f"lot {lot_code} is not on return {ret['code']}")
        if line["disposition"] != "pending":
            raise ConflictError(
                f"lot {line['lot_code']} already dispositioned {line['disposition']}"
            )
        credit_id = None
        if disposition == "credit":
            amount = int(line["received_quantity"] or 0) * int(line["unit_price_cents"])
            if amount <= 0:
                raise ConflictError("nothing received on this line to credit")
            note = credit_notes.create_credit_note(
                store,
                entry.actor,
                credit_note_code or "",
                ret["customer_code"],
                amount,
                f"Return {ret['code']} lot {line['lot_code']}",
                invoice_code=ret["invoice_code"],
                return_ref=ret["code"],
            )
            credit_id = int(note["id"])
        entry.code = ret["code"]
        entry.detail = f"lot={line['lot_code']} {disposition}"
        store.conn.execute(
            "UPDATE return_lines SET disposition = ?, credit_note_id = ? WHERE id = ?",
            (disposition, credit_id, line["id"]),
        )
        store.conn.execute(
            "UPDATE customer_returns SET status = 'inspected' WHERE id = ?", (ret["id"],)
        )
    return get_return(store, code)


def close_return(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Close a return once every line has a disposition."""
    with store.audited(actor, "close", "customer_return", code) as entry:
        ret = get_return(store, code)
        pending = [line["lot_code"] for line in ret["lines"] if line["disposition"] == "pending"]
        if ret["status"] not in ("received", "inspected") or pending:
            raise ConflictError(
                f"return {ret['code']} is {ret['status']}"
                + (f"; pending lots: {', '.join(pending)}" if pending else "")
            )
        entry.code = ret["code"]
        store.conn.execute(
            "UPDATE customer_returns SET status = 'closed' WHERE id = ?", (ret["id"],)
        )
    return get_return(store, code)


def reject_return(store: Store, actor: str | None, code: str, reason: str) -> dict[str, Any]:
    """Reject an authorised return before receipt, freeing its quantities."""
    if not reason.strip():
        raise ValidationError("rejecting a return needs a reason")
    with store.audited(actor, "reject", "customer_return", code) as entry:
        ret = get_return(store, code)
        if ret["status"] != "authorised":
            raise ConflictError(f"return {ret['code']} is {ret['status']}; cannot reject")
        entry.code, entry.detail = ret["code"], reason.strip()
        store.conn.execute(
            "UPDATE customer_returns SET status = 'rejected' WHERE id = ?", (ret["id"],)
        )
    return get_return(store, code)


def return_rate_report(store: Store) -> dict[str, Any]:
    """Returned share of shipped quantity by customer and by alloy, in
    basis points. Only received quantities count as returned."""
    by_customer = store.rows(
        "SELECT c.code AS customer_code, SUM(sl.quantity) AS shipped, "
        "COALESCE((SELECT SUM(rl.received_quantity) FROM return_lines rl "
        "JOIN customer_returns r ON r.id = rl.return_id "
        "JOIN shipment_lines rsl ON rsl.id = rl.shipment_line_id "
        "JOIN shipments rs ON rs.id = rsl.shipment_id "
        "WHERE rs.customer_id = c.id AND r.status != 'rejected'), 0) AS returned "
        "FROM shipment_lines sl JOIN shipments s ON s.id = sl.shipment_id "
        "JOIN customers c ON c.id = s.customer_id "
        "WHERE s.status IN ('dispatched', 'delivered') GROUP BY c.id ORDER BY c.code"
    )
    by_alloy = store.rows(
        "SELECT a.code AS alloy_code, SUM(sl.quantity) AS shipped, "
        "COALESCE((SELECT SUM(rl.received_quantity) FROM return_lines rl "
        "JOIN customer_returns r ON r.id = rl.return_id "
        "JOIN shipment_lines rsl ON rsl.id = rl.shipment_line_id "
        "JOIN orders ro ON ro.id = rsl.order_id "
        "WHERE ro.alloy_id = a.id AND r.status != 'rejected'), 0) AS returned "
        "FROM shipment_lines sl JOIN shipments s ON s.id = sl.shipment_id "
        "JOIN orders o ON o.id = sl.order_id JOIN alloys a ON a.id = o.alloy_id "
        "WHERE s.status IN ('dispatched', 'delivered') GROUP BY a.id ORDER BY a.code"
    )
    for rows in (by_customer, by_alloy):
        for row in rows:
            shipped = int(row["shipped"])
            row["return_rate_bp"] = int(row["returned"]) * 10_000 // shipped if shipped else 0
    return {"by_customer": by_customer, "by_alloy": by_alloy}
