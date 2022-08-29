"""Quotations: priced offers to a customer, built line by line.

A quotation is draft while lines are added, then sent; from sent it is
accepted (creating one confirmed casting order per line), rejected, or
expired once its validity date passes. Lines carry part, alloy, quantity,
unit price, a one-off tooling charge and lead time. The cost build-up
against a rate card lives in quote_costing.py; accepting is in
quote_decisions.py, so this module owns the offer itself."""

from typing import Any

from meltmark import alloys, customers, rate_cards, specs, tooling
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    parse_date,
    require_non_negative,
    require_positive,
)

_SELECT = (
    "SELECT q.*, c.code AS customer_code, r.code AS rate_card_code "
    "FROM quotations q JOIN customers c ON c.id = q.customer_id "
    "LEFT JOIN rate_cards r ON r.id = q.rate_card_id "
)
_LINE_SELECT = (
    "SELECT l.*, a.code AS alloy_code, t.code AS tooling_code, o.code AS order_code "
    "FROM quote_lines l JOIN alloys a ON a.id = l.alloy_id "
    "LEFT JOIN tooling t ON t.id = l.tooling_id "
    "LEFT JOIN orders o ON o.id = l.order_id "
)


def create_quotation(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    valid_until: str,
    lead_time_days: int,
    rate_card_code: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "quotation code")
    valid = parse_date(valid_until, "valid until").isoformat()
    require_non_negative(lead_time_days, "lead time days")
    with store.mutation(actor) as who:
        customer = customers.get_customer(store, customer_code)
        card_id = None
        if rate_card_code:
            card_id = rate_cards.require_active_rate_card(store, rate_card_code)["id"]
        store.insert_unique(
            "INSERT INTO quotations (code, customer_id, rate_card_id, valid_until, "
            "lead_time_days, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, customer["id"], card_id, valid, lead_time_days, notes.strip(), utc_now()),
            "quotation",
            code,
        )
        store.audit(who, "create", "quotation", code, f"customer={customer['code']}")
    return get_quotation(store, code)


def add_line(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    alloy_code: str,
    quantity: int,
    casting_weight_g: int,
    unit_price_cents: int,
    tooling_code: str | None = None,
    revision: str = "A",
    tooling_charge_cents: int = 0,
    lead_time_days: int | None = None,
) -> dict[str, Any]:
    """Add one priced line to a draft quotation. Sent offers are frozen:
    changing a price after sending would rewrite what the customer saw."""
    part_number = clean_text(part_number, "part number")
    revision = clean_text(revision, "revision").upper()
    require_positive(quantity, "quantity")
    require_positive(casting_weight_g, "casting weight")
    require_non_negative(unit_price_cents, "unit price")
    require_non_negative(tooling_charge_cents, "tooling charge")
    if lead_time_days is not None:
        require_non_negative(lead_time_days, "line lead time days")
    with store.mutation(actor) as who:
        quote = _quote_row(store, code)
        if quote["status"] != "draft":
            raise ConflictError(f"quotation {quote['code']} is {quote['status']}; lines are frozen")
        alloy = alloys.require_alloy(store, alloy_code)
        tooling_id = _checked_tooling(store, tooling_code, alloy)
        next_no = store.aggregate(
            "SELECT COALESCE(MAX(line_no), 0) + 1 AS n FROM quote_lines WHERE quote_id = ?",
            (quote["id"],),
        )["n"]
        store.conn.execute(
            "INSERT INTO quote_lines (quote_id, line_no, part_number, revision, alloy_id, "
            "tooling_id, quantity, casting_weight_g, unit_price_cents, "
            "tooling_charge_cents, lead_time_days) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                quote["id"],
                next_no,
                part_number,
                revision,
                alloy["id"],
                tooling_id,
                quantity,
                casting_weight_g,
                unit_price_cents,
                tooling_charge_cents,
                lead_time_days,
            ),
        )
        store.audit(who, "add_line", "quotation", quote["code"], f"line {next_no} {part_number}")
    return get_quotation(store, code)


def _checked_tooling(store: Store, tooling_code: str | None, alloy: dict[str, Any]) -> int | None:
    if not tooling_code:
        return None
    tool = tooling.get_tooling(store, tooling_code)
    if tool["alloy_id"] is not None and tool["alloy_id"] != alloy["id"]:
        raise ConflictError(
            f"tooling {tool['code']} is tied to alloy {tool['alloy_code']}, not {alloy['code']}"
        )
    return int(tool["id"])


def _quote_row(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "quotation code")
    return store.one_or_raise(_SELECT + "WHERE q.code = ?", (cleaned,), "quotation", cleaned)


def quote_lines(store: Store, quote_id: int) -> list[dict[str, Any]]:
    lines = store.rows(_LINE_SELECT + "WHERE l.quote_id = ? ORDER BY l.line_no", (quote_id,))
    for line in lines:
        line["line_total_cents"] = int(line["quantity"]) * int(line["unit_price_cents"]) + int(
            line["tooling_charge_cents"]
        )
        line["casting_total_g"] = int(line["quantity"]) * int(line["casting_weight_g"])
    return lines


def get_quotation(store: Store, code: str) -> dict[str, Any]:
    quote = _quote_row(store, code)
    quote["lines"] = quote_lines(store, int(quote["id"]))
    quote["total_cents"] = sum(int(line["line_total_cents"]) for line in quote["lines"])
    quote["tooling_total_cents"] = sum(int(line["tooling_charge_cents"]) for line in quote["lines"])
    quote["allowed_transitions"] = list(specs.QUOTE_TRANSITIONS[quote["status"]])
    return quote


def list_quotations(
    store: Store, status: str | None = None, customer_code: str | None = None
) -> list[dict[str, Any]]:
    wanted = specs.check_member(status, specs.QUOTE_STATUSES, "status") if status else None
    customer = clean_code(customer_code, "customer code") if customer_code else None
    rows = store.rows(
        "SELECT q.*, c.code AS customer_code, r.code AS rate_card_code, "
        "COUNT(l.id) AS lines, COALESCE(SUM(l.quantity * l.unit_price_cents "
        "+ l.tooling_charge_cents), 0) AS total_cents FROM quotations q "
        "JOIN customers c ON c.id = q.customer_id "
        "LEFT JOIN rate_cards r ON r.id = q.rate_card_id "
        "LEFT JOIN quote_lines l ON l.quote_id = q.id "
        "WHERE (? IS NULL OR q.status = ?) AND (? IS NULL OR c.code = ?) "
        "GROUP BY q.id ORDER BY q.code",
        (wanted, wanted, customer, customer),
    )
    return rows


def remove_line(store: Store, actor: str | None, code: str, line_no: int) -> dict[str, Any]:
    """Remove a draft line and renumber the rest, so line numbers the
    customer will see stay contiguous from 1."""
    require_positive(line_no, "line number")
    with store.mutation(actor) as who:
        quote = _quote_row(store, code)
        if quote["status"] != "draft":
            raise ConflictError(f"quotation {quote['code']} is {quote['status']}; lines are frozen")
        cursor = store.conn.execute(
            "DELETE FROM quote_lines WHERE quote_id = ? AND line_no = ?", (quote["id"], line_no)
        )
        if cursor.rowcount == 0:
            raise ValidationError(f"quotation {quote['code']} has no line {line_no}")
        # Renumber through negative values so the unique constraint holds
        # at every intermediate step.
        store.conn.execute(
            "UPDATE quote_lines SET line_no = -line_no WHERE quote_id = ? AND line_no > ?",
            (quote["id"], line_no),
        )
        store.conn.execute(
            "UPDATE quote_lines SET line_no = -line_no - 1 WHERE quote_id = ? AND line_no < 0",
            (quote["id"],),
        )
        store.audit(who, "remove_line", "quotation", quote["code"], f"line {line_no}")
    return get_quotation(store, code)
