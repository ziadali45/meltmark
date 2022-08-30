"""Quotation decisions: send, reject, expire, cancel, and accept.

Accepting creates one confirmed casting order per line in the same
transaction, priced and weighted exactly as quoted, due lead-time days
after acceptance. If any line cannot become an order — retired alloy,
unavailable tooling, a colliding order code — nothing is created and the
quotation stays sent, so the failure is fixed and retried, not half-done."""

from datetime import date, timedelta
from typing import Any

from meltmark import orders, quotations, specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import parse_date


def _move(store: Store, actor: str | None, code: str, target: str, detail: str) -> dict[str, Any]:
    with store.mutation(actor) as who:
        quote = quotations.get_quotation(store, code)
        specs.check_transition(
            "quotation", quote["code"], quote["status"], target, specs.QUOTE_TRANSITIONS
        )
        if target == "sent" and not quote["lines"]:
            raise ConflictError(f"quotation {quote['code']} has no lines to send")
        decided = utc_now() if target in ("rejected", "expired", "cancelled") else None
        store.conn.execute(
            "UPDATE quotations SET status = ?, decided_at = COALESCE(?, decided_at) WHERE id = ?",
            (target, decided, quote["id"]),
        )
        store.audit(who, target, "quotation", quote["code"], detail)
    return quotations.get_quotation(store, code)


def send_quotation(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    return _move(store, actor, code, "sent", "offer sent to customer")


def reject_quotation(
    store: Store, actor: str | None, code: str, reason: str = ""
) -> dict[str, Any]:
    return _move(store, actor, code, "rejected", reason.strip() or "rejected by customer")


def cancel_quotation(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    return _move(store, actor, code, "cancelled", "withdrawn before a decision")


def expire_quotation(
    store: Store, actor: str | None, code: str, as_of: str | None = None
) -> dict[str, Any]:
    """Expire a sent quotation whose validity date has passed. Expiring
    early is refused: the customer still holds a live offer."""
    today = parse_date(as_of, "as of") if as_of else date.today()
    quote = quotations.get_quotation(store, code)
    if parse_date(quote["valid_until"], "valid until") >= today:
        raise ConflictError(
            f"quotation {quote['code']} is valid until {quote['valid_until']}; not expired"
        )
    return _move(store, actor, code, "expired", f"validity ended {quote['valid_until']}")


def expire_overdue(store: Store, actor: str | None, as_of: str | None = None) -> dict[str, Any]:
    """Expire every sent quotation past its validity date, in one
    transaction. Drafts never expire; they were never offered."""
    today = parse_date(as_of, "as of") if as_of else date.today()
    expired: list[str] = []
    with store.mutation(actor) as who:
        rows = store.rows(
            "SELECT code, valid_until FROM quotations WHERE status = 'sent' "
            "AND valid_until < ? ORDER BY code",
            (today.isoformat(),),
        )
        for row in rows:
            store.conn.execute(
                "UPDATE quotations SET status = 'expired', decided_at = ? WHERE code = ?",
                (utc_now(), row["code"]),
            )
            store.audit(
                who, "expired", "quotation", row["code"], f"validity ended {row['valid_until']}"
            )
            expired.append(row["code"])
    return {"as_of": today.isoformat(), "expired": expired}


def accept_quotation(
    store: Store,
    actor: str | None,
    code: str,
    order_prefix: str | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    """Accept a sent, still-valid quotation into confirmed orders.

    Order codes are ``<prefix>-<line>`` (prefix defaults to the quotation
    code); due dates are acceptance plus the line or quotation lead time."""
    today = parse_date(as_of, "as of") if as_of else date.today()
    created: list[str] = []
    with store.mutation(actor) as who:
        quote = quotations.get_quotation(store, code)
        specs.check_transition(
            "quotation", quote["code"], quote["status"], "accepted", specs.QUOTE_TRANSITIONS
        )
        if parse_date(quote["valid_until"], "valid until") < today:
            raise ConflictError(
                f"quotation {quote['code']} expired on {quote['valid_until']}; "
                "it cannot be accepted"
            )
        prefix = (order_prefix or quote["code"]).strip().upper()
        for line in quote["lines"]:
            lead = line["lead_time_days"]
            if lead is None:
                lead = quote["lead_time_days"]
            order = orders.create_order(
                store,
                who,
                f"{prefix}-{line['line_no']}",
                quote["customer_code"],
                line["alloy_code"],
                line["part_number"],
                int(line["quantity"]),
                int(line["casting_weight_g"]),
                int(line["unit_price_cents"]),
                tooling_code=line["tooling_code"],
                revision=line["revision"],
                due_date=(today + timedelta(days=int(lead))).isoformat(),
            )
            orders.transition(store, who, order["code"], "confirmed")
            store.conn.execute(
                "UPDATE quote_lines SET order_id = ? WHERE id = ?", (order["id"], line["id"])
            )
            created.append(order["code"])
        store.conn.execute(
            "UPDATE quotations SET status = 'accepted', decided_at = ? WHERE id = ?",
            (utc_now(), quote["id"]),
        )
        store.audit(who, "accepted", "quotation", quote["code"], f"orders {', '.join(created)}")
    result = quotations.get_quotation(store, code)
    result["created_orders"] = created
    return result
