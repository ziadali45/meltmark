"""Carriers and freight: castings leave on booked lanes at a
quoted price, and the carrier invoice is checked against that
quote before it is paid.

A booking carries origin, destination, weight and the quoted
cents; delivery records the date and the invoiced cents, so
invoice variance and late days are derived from the same row.
Damage, loss, delay or shortage on a delivered booking opens
a claim whose recovery is settled against the amount claimed.
Freight cost per kilogram by carrier and lane comes from the
bookings themselves, never from a separate spreadsheet."""

from datetime import date
from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text


def create_carrier(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str = "road",
    payment_terms_days: int = 30,
    insurance_limit_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one carrier the foundry can book freight with."""
    cleaned = clean_code(code, "carrier code")
    if kind not in specs.CARRIER_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.CARRIER_KINDS)}")
    if payment_terms_days < 0 or insurance_limit_cents < 0:
        raise ValidationError("payment terms and insurance limit must not be negative")
    store.insert_audited(
        actor,
        "carrier",
        cleaned,
        f"name={name.strip()} kind={kind}",
        "carriers",
        {
            "code": cleaned,
            "name": clean_text(name, "carrier name"),
            "kind": kind,
            "payment_terms_days": payment_terms_days,
            "insurance_limit_cents": insurance_limit_cents,
            "status": "active",
            "notes": notes.strip(),
        },
        "carrier",
    )
    return get_carrier(store, cleaned)


def _decorate_carriers(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "freight_bookings", "carrier_id", "bookings", "booked_on, code")
    for row in rows:
        bookings = row["bookings"]
        delivered = [b for b in bookings if b["delivered_on"]]
        row["bookings_count"] = len(bookings)
        row["delivered_count"] = len(delivered)
        row["quoted_cents"] = sum(int(b["quoted_cents"]) for b in bookings)
        row["invoiced_cents"] = sum(int(b["invoiced_cents"] or 0) for b in bookings)
        row["weight_kg"] = sum(int(b["weight_kg"]) for b in bookings)
    return rows


def get_carrier(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM carriers WHERE code = ?", code, "carrier", "carrier code")
    return _decorate_carriers(store, [row])[0]


def list_carriers(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM carriers",
        [
            specs.member_filter("kind = ?", kind, specs.CARRIER_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.CARRIER_STATUSES, "status"),
        ],
        "name, code",
    )
    return _decorate_carriers(store, rows)


# Active, suspended, retired; retired is terminal.
set_carrier_status = transitions.status_setter(
    "carrier", "carriers", "carrier", get_carrier, specs.CARRIER_STATUSES,
    final=("retired",), final_suffix="; status is final",
    action="carrier_status", allow_noop=True, detail_arrow=True,
)  # fmt: skip


def _late_days(booking: dict[str, Any]) -> int | None:
    if not booking["promised_on"] or not booking["delivered_on"]:
        return None
    promised = date.fromisoformat(str(booking["promised_on"]))
    delivered = date.fromisoformat(str(booking["delivered_on"]))
    return max(0, (delivered - promised).days)
