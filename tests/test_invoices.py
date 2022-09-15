import pytest

from meltmark import invoices, shipments
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, seed_accepted_lot


def dispatched_shipment(store: Store, quantity: int = 3) -> None:
    seed_accepted_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", quantity, packing_g=1_000)
    shipments.dispatch_shipment(store, ACTOR, "SH-1", at="2026-12-27T08:00:00+00:00")


def test_invoice_tax_and_issue(store: Store) -> None:
    dispatched_shipment(store)
    invoice = invoices.create_invoice(store, ACTOR, "INV-1", "SH-1", tax_bp=2_000)
    assert invoice["subtotal_cents"] == 3 * 4_599
    assert invoice["tax_cents"] == 2_759  # 20% of 13797 = 2759.4, half-up rule
    assert invoice["total_cents"] == 16_556
    assert invoice["lines"][0]["tax_cents"] == 2_759
    assert invoice["balance_cents"] == 16_556
    issued = invoices.issue_invoice(store, ACTOR, "INV-1", issued_at="2027-01-05", terms_days=30)
    assert issued["status"] == "issued"
    assert issued["due_date"] == "2027-02-04"
    with pytest.raises(ConflictError, match="nothing left to invoice"):
        invoices.create_invoice(store, ACTOR, "INV-2", "SH-1")


def test_partial_invoicing_never_exceeds_shipped(store: Store) -> None:
    dispatched_shipment(store, quantity=4)
    first = invoices.create_invoice(store, ACTOR, "INV-1", "SH-1", quantities={"LOT-1": 1})
    assert first["subtotal_cents"] == 4_599
    with pytest.raises(ConflictError, match="3 uninvoiced"):
        invoices.create_invoice(store, ACTOR, "INV-2", "SH-1", quantities={"LOT-1": 4})
    rest = invoices.create_invoice(store, ACTOR, "INV-2", "SH-1")
    assert rest["subtotal_cents"] == 3 * 4_599
    invoices.void_invoice(store, ACTOR, "INV-1")
    again = invoices.create_invoice(store, ACTOR, "INV-3", "SH-1")
    assert again["subtotal_cents"] == 4_599


def test_invoice_needs_dispatch(store: Store) -> None:
    seed_accepted_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 2)
    with pytest.raises(ConflictError, match="invoice after dispatch"):
        invoices.create_invoice(store, ACTOR, "INV-1", "SH-1")
