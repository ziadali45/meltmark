"""Consignment stock: castings held at the customer site and
owned by the foundry until withdrawn into the customer's line.

An account is one part at one customer site with a unit price
and a minimum quantity. Stock on hand is deliveries and
returns minus withdrawals; a physical count is recorded as an
event and its variance against book stock is shown, never
silently written over. Withdrawn value is what becomes
invoiceable, so it is totalled from the same events."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def create_account(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    part_number: str,
    site: str = "",
    unit_price_cents: int = 0,
    min_quantity: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Open one consignment account for a part at a customer."""
    cleaned = clean_code(code, "account code")
    if unit_price_cents < 0 or min_quantity < 0:
        raise ValidationError("unit price and minimum quantity must not be negative")
    store.insert_audited(
        actor,
        "consignment_account",
        cleaned,
        f"customer={customer_code.strip()} part={part_number.strip()}",
        "consignment_accounts",
        {
            "code": cleaned,
            "customer_code": clean_text(customer_code, "customer code"),
            "part_number": clean_text(part_number, "part number"),
            "site": site.strip(),
            "unit_price_cents": unit_price_cents,
            "min_quantity": min_quantity,
            "status": "active",
            "notes": notes.strip(),
        },
        "consignment account",
    )
    return get_account(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "consignment_events", "account_id", "events", "event_on, code")
    for row in rows:
        events = row["events"]
        delivered = sum(int(e["quantity"]) for e in events if e["kind"] == "delivery")
        returned = sum(int(e["quantity"]) for e in events if e["kind"] == "return")
        withdrawn = sum(int(e["quantity"]) for e in events if e["kind"] == "withdrawal")
        counts = [e for e in events if e["kind"] == "count"]
        on_hand = delivered + returned - withdrawn
        row["delivered"] = delivered
        row["returned"] = returned
        row["withdrawn"] = withdrawn
        row["on_hand"] = on_hand
        row["below_minimum"] = on_hand < int(row["min_quantity"])
        row["stock_value_cents"] = on_hand * int(row["unit_price_cents"])
        row["withdrawn_value_cents"] = withdrawn * int(row["unit_price_cents"])
        row["last_count"] = counts[-1]["quantity"] if counts else None
        row["count_variance"] = int(counts[-1]["quantity"]) - on_hand if counts else None
    return rows


def get_account(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM consignment_accounts WHERE code = ?",
        code,
        "consignment account",
        "account code",
    )
    return _decorate(store, [row])[0]


def list_accounts(
    store: Store,
    customer_code: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM consignment_accounts",
        [
            ("customer_code = ?", customer_code.strip() if customer_code else None),
            specs.member_filter("status = ?", status, specs.CONSIGNMENT_STATUSES, "status"),
        ],
        "customer_code, part_number, code",
    )
    return _decorate(store, rows)


# Active, suspended, closed; closed is terminal.
set_account_status = transitions.status_setter(
    "consignment_account", "consignment_accounts", "consignment account",
    get_account, specs.CONSIGNMENT_STATUSES, final=("closed",),
    final_suffix="; status is final", action="consignment_account_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def record_event(
    store: Store,
    actor: str | None,
    code: str,
    account_code: str,
    kind: str,
    quantity: int,
    event_on: str | None = None,
    reference: str = "",
    notes: str = "",
) -> dict[str, Any]:
    """Record a delivery, withdrawal, return or physical count.

    Withdrawals are refused beyond book stock and from closed
    or suspended accounts; deliveries need an active account.
    Counts may be zero and never rewrite book stock."""
    cleaned = clean_code(code, "event code")
    if kind not in specs.CONSIGNMENT_EVENT_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.CONSIGNMENT_EVENT_KINDS)}")
    if kind == "count":
        if quantity < 0:
            raise ValidationError("count quantity must not be negative")
    else:
        require_positive(quantity, "quantity")
    account = get_account(store, account_code)
    if account["status"] == "closed":
        raise ConflictError(f"account {account['code']} is closed; no events")
    if kind in ("delivery", "withdrawal") and account["status"] != "active":
        raise ConflictError(f"account {account['code']} is {account['status']}")
    if kind == "withdrawal" and quantity > int(account["on_hand"]):
        raise ConflictError(
            f"withdrawal of {quantity} exceeds book stock {account['on_hand']} "
            f"on account {account['code']}"
        )
    store.insert_audited(
        actor,
        "consignment_event",
        cleaned,
        f"account={account['code']} kind={kind} quantity={quantity}",
        "consignment_events",
        {
            "code": cleaned,
            "account_id": account["id"],
            "kind": kind,
            "quantity": quantity,
            "event_on": date_or_today(event_on, "event date"),
            "reference": reference.strip(),
            "notes": notes.strip(),
        },
        "consignment event",
    )
    return get_account(store, account["code"])


def report(store: Store) -> dict[str, Any]:
    """Stock, values and the accounts needing attention."""
    rows = list_accounts(store)
    return {
        "accounts": len(rows),
        "units_on_hand": sum(int(r["on_hand"]) for r in rows),
        "stock_value_cents": sum(int(r["stock_value_cents"]) for r in rows),
        "withdrawn_value_cents": sum(int(r["withdrawn_value_cents"]) for r in rows),
        "below_minimum": [
            {
                "code": r["code"],
                "customer_code": r["customer_code"],
                "part_number": r["part_number"],
                "on_hand": r["on_hand"],
                "min_quantity": r["min_quantity"],
            }
            for r in rows
            if r["below_minimum"] and r["status"] == "active"
        ],
        "count_variances": [
            {
                "code": r["code"],
                "customer_code": r["customer_code"],
                "on_hand": r["on_hand"],
                "last_count": r["last_count"],
                "variance": r["count_variance"],
            }
            for r in rows
            if r["count_variance"]
        ],
        "by_customer": _by_customer(rows),
    }


def _by_customer(rows: Rows) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        entry = grouped.setdefault(
            str(row["customer_code"]),
            {
                "customer_code": row["customer_code"],
                "accounts": 0,
                "units_on_hand": 0,
                "stock_value_cents": 0,
                "withdrawn_value_cents": 0,
            },
        )
        entry["accounts"] += 1
        entry["units_on_hand"] += int(row["on_hand"])
        entry["stock_value_cents"] += int(row["stock_value_cents"])
        entry["withdrawn_value_cents"] += int(row["withdrawn_value_cents"])
    return [grouped[key] for key in sorted(grouped)]
