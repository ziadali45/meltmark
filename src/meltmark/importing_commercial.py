"""Bundle import for commercial sections (bundle v3).

Recorded state is restored by business code without re-running the
commercial rules: an accepted quote's orders, a received purchase
order's lots and an issued invoice's balances already exist as their
own rows, so nothing is created twice."""

from typing import Any

from meltmark import specs
from meltmark.bundle_rows import (
    ASSET_FIELDS,
    CUSTOMER_FIELD,
    LOT_FIELD,
    Handler,
    created_at,
    insert_recorded,
    integer,
    opt_text,
    recorded_handler,
    resolve,
)
from meltmark.bundle_rows import row as bundle_row
from meltmark.bundle_rows import text as bundle_text
from meltmark.errors import NotFoundError, ValidationError
from meltmark.store import Store


def _goods_receipt_section(store: Store, actor: str, raw: Any, index: int) -> None:
    """A receipt names its purchase-order line by order code and line
    number, a composite reference a plain code cannot carry."""
    fields = {
        "code",
        "purchase_order_code",
        "line_no",
        "material_lot_code",
        "mass_g",
        "cert_ref",
        "received_at",
        "actor",
        "created_at",
    }
    data = bundle_row(raw, "goods_receipts", index, fields)
    po_id = resolve(store, "purchase_order", bundle_text(data, "purchase_order_code"))
    line = store.one(
        "SELECT id FROM po_lines WHERE po_id = ? AND line_no = ?",
        (po_id, integer(data, "line_no")),
    )
    if line is None:
        raise NotFoundError(
            f"purchase order {data['purchase_order_code']} has no line {data['line_no']}"
        )
    insert_recorded(
        store,
        "goods_receipt",
        {
            "code": bundle_text(data, "code"),
            "po_line_id": int(line["id"]),
            "material_lot_id": resolve(
                store, "material_lot", bundle_text(data, "material_lot_code")
            ),
            "mass_g": integer(data, "mass_g"),
            "cert_ref": opt_text(data, "cert_ref") or "",
            "received_at": bundle_text(data, "received_at"),
            "actor": bundle_text(data, "actor"),
            "created_at": created_at(data),
        },
        bundle_text(data, "code"),
    )
    store.audit(actor, "import", "goods_receipt", bundle_text(data, "code"))


def _invoice_section(store: Store, actor: str, raw: Any, index: int) -> None:
    """An invoice line names the shipment line it bills by lot code
    within the invoice's shipment."""
    fields = {
        "code",
        "customer_code",
        "shipment_code",
        "status",
        "tax_bp",
        "subtotal_cents",
        "tax_cents",
        "total_cents",
        "issued_at",
        "due_date",
        "created_at",
        "lines",
    }
    data = bundle_row(raw, "invoices", index, fields)
    shipment_id = resolve(store, "shipment", bundle_text(data, "shipment_code"))
    invoice_id = insert_recorded(
        store,
        "invoice",
        {
            "code": bundle_text(data, "code"),
            "customer_id": resolve(store, "customer", bundle_text(data, "customer_code")),
            "shipment_id": shipment_id,
            "status": specs.check_member(
                opt_text(data, "status") or "draft", specs.INVOICE_STATUSES, "status"
            ),
            "tax_bp": integer(data, "tax_bp") if "tax_bp" in data else 0,
            "subtotal_cents": integer(data, "subtotal_cents"),
            "tax_cents": integer(data, "tax_cents") if "tax_cents" in data else 0,
            "total_cents": integer(data, "total_cents"),
            "issued_at": opt_text(data, "issued_at"),
            "due_date": opt_text(data, "due_date"),
            "created_at": created_at(data),
        },
        bundle_text(data, "code"),
    )
    lines = data.get("lines", [])
    if not isinstance(lines, list):
        raise ValidationError(f"invoices[{index}].lines must be a list")
    for j, item in enumerate(lines):
        entry = bundle_row(
            item,
            f"invoices[{index}].lines",
            j,
            {"lot_code", "quantity", "unit_price_cents", "amount_cents", "tax_cents"},
        )
        shipment_line = store.one(
            "SELECT sl.id FROM shipment_lines sl JOIN lots l ON l.id = sl.lot_id "
            "WHERE sl.shipment_id = ? AND l.code = ?",
            (shipment_id, bundle_text(entry, "lot_code")),
        )
        if shipment_line is None:
            raise NotFoundError(
                f"shipment {data['shipment_code']} has no line for lot {entry['lot_code']}"
            )
        insert_recorded(
            store,
            "invoice_line",
            {
                "invoice_id": invoice_id,
                "shipment_line_id": int(shipment_line["id"]),
                "quantity": integer(entry, "quantity"),
                "unit_price_cents": integer(entry, "unit_price_cents"),
                "amount_cents": integer(entry, "amount_cents"),
                "tax_cents": integer(entry, "tax_cents") if "tax_cents" in entry else 0,
            },
        )
    store.audit(actor, "import", "invoice", bundle_text(data, "code"))


# Rate cards and suppliers are reference data other sections point at;
# the rest restore after production and operations rows exist.
COMMERCIAL_REFERENCE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "rate_cards",
        recorded_handler(
            "rate_cards",
            "rate_card",
            (
                ("code", "text"),
                ("name", "text"),
                ("material_cents_per_kg", "int"),
                ("energy_milli_kwh_per_kg", "int"),
                ("energy_cents_per_kwh", "int"),
                ("labour_minutes_per_unit", "int"),
                ("labour_cents_per_minute", "int"),
                ("overhead_bp", "int0"),
                ("status", "member", specs.RATE_CARD_STATUSES, "active"),
            ),
        ),
    ),
    (
        "suppliers",
        recorded_handler(
            "suppliers",
            "supplier",
            (
                ("code", "text"),
                ("name", "text"),
                ("contact", "text0"),
                ("lead_time_days", "int0"),
                ("payment_terms_days", "int0"),
                ("status", "member", specs.SUPPLIER_STATUSES, "active"),
            ),
        ),
    ),
)

COMMERCIAL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "quotations",
        recorded_handler(
            "quotations",
            "quotation",
            (
                ("code", "text"),
                CUSTOMER_FIELD,
                ("rate_card_id", "opt_ref", "rate_card", "rate_card_code"),
                ("status", "member", specs.QUOTE_STATUSES, "draft"),
                ("valid_until", "opt_text"),
                ("lead_time_days", "opt_int"),
                ("notes", "text0"),
                ("decided_at", "opt_text"),
            ),
            nested_specs=(
                (
                    "lines",
                    "quote_line",
                    "quote_id",
                    (
                        ("line_no", "int"),
                        ("part_number", "text"),
                        ("revision", "text0"),
                        ("alloy_id", "ref", "alloy", "alloy_code"),
                        ("tooling_id", "opt_ref", "tooling", "tooling_code"),
                        ("quantity", "int"),
                        ("casting_weight_g", "int"),
                        ("unit_price_cents", "int"),
                        ("tooling_charge_cents", "int0"),
                        ("lead_time_days", "opt_int"),
                        ("order_id", "opt_ref", "order", "order_code"),
                    ),
                ),
            ),
        ),
    ),
    (
        "purchase_orders",
        recorded_handler(
            "purchase_orders",
            "purchase_order",
            (
                ("code", "text"),
                ("supplier_id", "ref", "supplier", "supplier_code"),
                ("status", "member", specs.PURCHASE_ORDER_STATUSES, "draft"),
                ("ordered_at", "opt_text"),
                ("expected_at", "opt_text"),
                ("notes", "text0"),
            ),
            nested_specs=(
                (
                    "lines",
                    "po_line",
                    "po_id",
                    (
                        ("line_no", "int"),
                        ("kind", "member", specs.MATERIAL_KINDS, None),
                        ("grade", "text0"),
                        ("alloy_id", "opt_ref", "alloy", "alloy_code"),
                        ("quantity_g", "int"),
                        ("received_g", "int0"),
                        ("unit_cost_cents_per_kg", "int0"),
                        ("delivery_date", "opt_text"),
                    ),
                ),
            ),
        ),
    ),
    ("goods_receipts", _goods_receipt_section),
    (
        "shipments",
        recorded_handler(
            "shipments",
            "shipment",
            (
                ("code", "text"),
                CUSTOMER_FIELD,
                ("status", "member", specs.SHIPMENT_STATUSES, "draft"),
                ("carrier", "text0"),
                ("reference", "text0"),
                ("dispatched_at", "opt_text"),
                ("delivered_at", "opt_text"),
            ),
            nested_specs=(
                (
                    "lines",
                    "shipment_line",
                    "shipment_id",
                    (
                        LOT_FIELD,
                        ("order_id", "ref", "order", "order_code"),
                        ("quantity", "int"),
                        ("unit_weight_g", "int"),
                        ("packing_g", "int0"),
                    ),
                ),
            ),
        ),
    ),
    ("invoices", _invoice_section),
    (
        "credit_notes",
        recorded_handler(
            "credit_notes",
            "credit_note",
            (
                ("code", "text"),
                CUSTOMER_FIELD,
                ("invoice_id", "opt_ref", "invoice", "invoice_code"),
                ("ncr_id", "opt_ref", "nonconformance", "ncr_code"),
                ("return_ref", "text0"),
                ("amount_cents", "int"),
                ("reason", "text"),
                ("status", "member", specs.CREDIT_NOTE_STATUSES, "issued"),
            ),
        ),
    ),
    (
        "payments",
        recorded_handler(
            "payments",
            "payment",
            (
                ("code", "text"),
                CUSTOMER_FIELD,
                ("amount_cents", "int"),
                ("method", "member", specs.PAYMENT_METHODS, "bank_transfer"),
                ("reference", "text0"),
                ("received_at", "text"),
            ),
            nested_specs=(
                (
                    "allocations",
                    "payment_allocation",
                    "payment_id",
                    (
                        ("invoice_id", "ref", "invoice", "invoice_code"),
                        ("amount_cents", "int"),
                    ),
                ),
            ),
        ),
    ),
    (
        "schedule_entries",
        recorded_handler(
            "schedule_entries",
            "schedule_entry",
            (
                ("code", "text"),
                ("kind", "member", specs.SCHEDULE_KINDS, None),
                *ASSET_FIELDS,
                ("heat_id", "opt_ref", "heat", "heat_code"),
                ("cycle_id", "opt_ref", "treatment_cycle", "cycle_code"),
                ("work_order_id", "opt_ref", "work_order", "work_order_code"),
                ("title", "text0"),
                ("starts_at", "text"),
                ("ends_at", "text"),
                ("status", "member", specs.SCHEDULE_STATUSES, "planned"),
            ),
            nested_specs=(
                (
                    "changes",
                    "schedule_change",
                    "entry_id",
                    (
                        ("old_starts_at", "text"),
                        ("old_ends_at", "text"),
                        ("new_starts_at", "text"),
                        ("new_ends_at", "text"),
                        ("reason", "text"),
                        ("actor", "text"),
                        ("created_at", "created"),
                    ),
                ),
            ),
        ),
    ),
    (
        "scrap_events",
        recorded_handler(
            "scrap_events",
            "scrap_event",
            (
                LOT_FIELD,
                ("quantity", "int"),
                ("reason_code", "member", specs.REASON_CODES, None),
                ("step", "text0"),
                ("actor", "text"),
            ),
            audit_field="lot_code",
        ),
    ),
)
