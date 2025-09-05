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
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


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


def _decorate_bookings(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "freight_claims", "booking_id", "claims", "opened_on, code")
    carriers = {int(r["id"]): str(r["code"]) for r in store.rows("SELECT id, code FROM carriers")}
    for row in rows:
        row["carrier_code"] = carriers.get(int(row["carrier_id"]), "")
        invoiced = row["invoiced_cents"]
        row["invoice_variance_cents"] = (
            int(invoiced) - int(row["quoted_cents"]) if invoiced is not None else None
        )
        row["late_days"] = _late_days(row)
        row["cents_per_kg"] = int(row["quoted_cents"]) // int(row["weight_kg"])
        row["open_claims"] = sum(1 for c in row["claims"] if c["status"] == "open")
    return rows


def create_booking(
    store: Store,
    actor: str | None,
    code: str,
    carrier_code: str,
    origin: str,
    destination: str,
    weight_kg: int,
    quoted_cents: int,
    booked_on: str | None = None,
    promised_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Book one lane movement at the carrier's quoted price."""
    cleaned = clean_code(code, "booking code")
    require_positive(weight_kg, "weight kg")
    require_positive(quoted_cents, "quoted cents")
    carrier = get_carrier(store, carrier_code)
    if carrier["status"] != "active":
        raise ConflictError(f"carrier {carrier['code']} is {carrier['status']}; cannot book")
    store.insert_audited(
        actor,
        "freight_booking",
        cleaned,
        f"carrier={carrier['code']} {origin.strip()}->{destination.strip()}",
        "freight_bookings",
        {
            "code": cleaned,
            "carrier_id": carrier["id"],
            "origin": clean_text(origin, "origin"),
            "destination": clean_text(destination, "destination"),
            "weight_kg": weight_kg,
            "quoted_cents": quoted_cents,
            "invoiced_cents": None,
            "status": "booked",
            "booked_on": date_or_today(booked_on, "booked date"),
            "promised_on": date_or_today(promised_on, "promised date") if promised_on else None,
            "delivered_on": None,
            "notes": notes.strip(),
        },
        "freight booking",
    )
    return get_booking(store, cleaned)


def get_booking(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM freight_bookings WHERE code = ?", code, "freight booking", "booking code"
    )
    return _decorate_bookings(store, [row])[0]


def list_bookings(store: Store, carrier_code: str | None = None, status: str | None = None) -> Rows:
    carrier_id = get_carrier(store, carrier_code)["id"] if carrier_code else None
    rows = store.filtered(
        "SELECT * FROM freight_bookings",
        [
            ("carrier_id = ?", carrier_id),
            specs.member_filter("status = ?", status, specs.FREIGHT_BOOKING_STATUSES, "status"),
        ],
        "booked_on, code",
    )
    return _decorate_bookings(store, rows)


# Booked, in transit, delivered, claimed, closed; closed is final.
set_booking_status = transitions.status_setter(
    "freight_booking", "freight_bookings", "freight booking", get_booking,
    specs.FREIGHT_BOOKING_STATUSES, final=("closed",),
    final_suffix="; status is final", action="freight_booking_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def record_delivery(
    store: Store,
    actor: str | None,
    booking_code: str,
    invoiced_cents: int,
    delivered_on: str | None = None,
) -> dict[str, Any]:
    """Record arrival and the carrier invoice against the quote."""
    if invoiced_cents < 0:
        raise ValidationError("invoiced cents must not be negative")
    booking = get_booking(store, booking_code)
    if booking["status"] not in ("booked", "in_transit"):
        raise ConflictError(f"booking {booking['code']} is {booking['status']}; cannot deliver")
    when = date_or_today(delivered_on, "delivered date")
    with store.audited(actor, "freight_delivery", "freight_booking", str(booking["code"])) as entry:
        entry.detail = f"invoiced={invoiced_cents} quoted={booking['quoted_cents']}"
        store.conn.execute(
            "UPDATE freight_bookings SET status = 'delivered', invoiced_cents = ?, "
            "delivered_on = ? WHERE id = ?",
            (invoiced_cents, when, booking["id"]),
        )
    return get_booking(store, str(booking["code"]))


def open_claim(
    store: Store,
    actor: str | None,
    code: str,
    booking_code: str,
    kind: str,
    claimed_cents: int,
    opened_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Open a damage, loss, delay or shortage claim on a booking."""
    cleaned = clean_code(code, "claim code")
    if kind not in specs.FREIGHT_CLAIM_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.FREIGHT_CLAIM_KINDS)}")
    require_positive(claimed_cents, "claimed cents")
    booking = get_booking(store, booking_code)
    if booking["status"] not in ("delivered", "claimed"):
        raise ConflictError(f"booking {booking['code']} is {booking['status']}; no claim yet")
    store.insert_audited(
        actor,
        "freight_claim",
        cleaned,
        f"booking={booking['code']} kind={kind} claimed={claimed_cents}",
        "freight_claims",
        {
            "code": cleaned,
            "booking_id": booking["id"],
            "kind": kind,
            "claimed_cents": claimed_cents,
            "recovered_cents": None,
            "status": "open",
            "opened_on": date_or_today(opened_on, "opened date"),
            "settled_on": None,
            "notes": notes.strip(),
        },
        "freight claim",
    )
    if booking["status"] == "delivered":
        set_booking_status(store, actor, str(booking["code"]), "claimed")
    return get_booking(store, str(booking["code"]))


def settle_claim(
    store: Store,
    actor: str | None,
    claim_code: str,
    status: str,
    recovered_cents: int = 0,
    settled_on: str | None = None,
) -> dict[str, Any]:
    """Settle or reject one claim with its recovered amount."""
    if status not in ("accepted", "rejected", "settled"):
        raise ValidationError("claim status must be accepted, rejected or settled")
    if recovered_cents < 0:
        raise ValidationError("recovered cents must not be negative")
    claim = store.by_code(
        "SELECT * FROM freight_claims WHERE code = ?", claim_code, "freight claim", "claim code"
    )
    if claim["status"] in ("rejected", "settled"):
        raise ConflictError(f"claim {claim['code']} is {claim['status']}; status is final")
    when = date_or_today(settled_on, "settled date")
    with store.audited(actor, "freight_claim_settle", "freight_claim", str(claim["code"])) as entry:
        entry.detail = f"{claim['status']}->{status} recovered={recovered_cents}"
        store.conn.execute(
            "UPDATE freight_claims SET status = ?, recovered_cents = ?, settled_on = ? "
            "WHERE id = ?",
            (status, recovered_cents, when, claim["id"]),
        )
    rows = store.rows(
        "SELECT b.code FROM freight_bookings b JOIN freight_claims c "
        "ON c.booking_id = b.id WHERE c.code = ?",
        (claim["code"],),
    )
    return get_booking(store, str(rows[0]["code"]))


def report(store: Store) -> dict[str, Any]:
    """Freight spend, invoice variance, lateness and open claims."""
    bookings = list_bookings(store)
    claims = [c for b in bookings for c in b["claims"]]
    return {
        "carriers": len(list_carriers(store)),
        "bookings": len(bookings),
        "weight_kg": sum(int(b["weight_kg"]) for b in bookings),
        "quoted_cents": sum(int(b["quoted_cents"]) for b in bookings),
        "invoiced_cents": sum(int(b["invoiced_cents"] or 0) for b in bookings),
        "invoice_variance_cents": sum(int(b["invoice_variance_cents"] or 0) for b in bookings),
        "over_invoiced": [
            {
                "code": b["code"],
                "carrier_code": b["carrier_code"],
                "quoted_cents": b["quoted_cents"],
                "invoiced_cents": b["invoiced_cents"],
                "variance_cents": b["invoice_variance_cents"],
            }
            for b in bookings
            if int(b["invoice_variance_cents"] or 0) > 0
        ],
        "late_deliveries": [
            {
                "code": b["code"],
                "carrier_code": b["carrier_code"],
                "promised_on": b["promised_on"],
                "delivered_on": b["delivered_on"],
                "late_days": b["late_days"],
            }
            for b in bookings
            if b["late_days"]
        ],
        "open_claims": [
            {
                "code": c["code"],
                "kind": c["kind"],
                "claimed_cents": c["claimed_cents"],
                "opened_on": c["opened_on"],
            }
            for c in claims
            if c["status"] == "open"
        ],
        "claimed_cents": sum(int(c["claimed_cents"]) for c in claims),
        "recovered_cents": sum(int(c["recovered_cents"] or 0) for c in claims),
        "by_carrier": _by_carrier(bookings),
    }


def _by_carrier(bookings: Rows) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for booking in bookings:
        entry = grouped.setdefault(
            str(booking["carrier_code"]),
            {
                "carrier_code": booking["carrier_code"],
                "bookings": 0,
                "weight_kg": 0,
                "quoted_cents": 0,
                "invoiced_cents": 0,
                "late": 0,
            },
        )
        entry["bookings"] += 1
        entry["weight_kg"] += int(booking["weight_kg"])
        entry["quoted_cents"] += int(booking["quoted_cents"])
        entry["invoiced_cents"] += int(booking["invoiced_cents"] or 0)
        entry["late"] += 1 if booking["late_days"] else 0
    for entry in grouped.values():
        entry["cents_per_kg"] = (
            entry["quoted_cents"] // entry["weight_kg"] if entry["weight_kg"] else 0
        )
    return [grouped[key] for key in sorted(grouped)]
