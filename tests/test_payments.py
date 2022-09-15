import pytest

from meltmark import invoices, payments
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR
from test_invoices import dispatched_shipment


def two_invoices(store: Store) -> None:
    dispatched_shipment(store, quantity=4)
    invoices.create_invoice(store, ACTOR, "INV-1", "SH-1", quantities={"LOT-1": 1})
    invoices.issue_invoice(store, ACTOR, "INV-1", issued_at="2027-01-01", terms_days=30)
    invoices.create_invoice(store, ACTOR, "INV-2", "SH-1", quantities={"LOT-1": 3})
    invoices.issue_invoice(store, ACTOR, "INV-2", issued_at="2027-01-10", terms_days=30)


def test_oldest_first_partial_allocation(store: Store) -> None:
    two_invoices(store)
    payments.record_payment(store, ACTOR, "PAY-1", "ACME", 5_000, received_at="2027-02-01")
    payment = payments.allocate_payment(store, ACTOR, "PAY-1")
    assert [(row["invoice_code"], row["amount_cents"]) for row in payment["allocations"]] == [
        ("INV-1", 4_599),
        ("INV-2", 401),
    ]
    assert payment["unallocated_cents"] == 0
    assert invoices.get_invoice(store, "INV-1")["status"] == "paid"
    second = invoices.get_invoice(store, "INV-2")
    assert second["status"] == "partially_paid"
    assert second["balance_cents"] == 3 * 4_599 - 401
    with pytest.raises(ConflictError, match="fully allocated"):
        payments.allocate_payment(store, ACTOR, "PAY-1")


def test_proportional_allocation_sums_exactly(store: Store) -> None:
    two_invoices(store)
    payments.record_payment(store, ACTOR, "PAY-1", "ACME", 1_000, received_at="2027-02-01")
    payment = payments.allocate_payment(store, ACTOR, "PAY-1", mode="proportional")
    shares = {row["invoice_code"]: row["amount_cents"] for row in payment["allocations"]}
    # Balances 4599 and 13797: a 1:3 split of 1000 is 250/750 exactly.
    assert shares == {"INV-1": 250, "INV-2": 750}
    assert payment["allocated_cents"] == 1_000


def test_overpayment_stays_unallocated(store: Store) -> None:
    two_invoices(store)
    payments.record_payment(store, ACTOR, "PAY-1", "ACME", 99_999, received_at="2027-02-01")
    payment = payments.allocate_payment(store, ACTOR, "PAY-1", invoice_codes=["INV-2"])
    assert payment["allocated_cents"] == 3 * 4_599
    assert payment["unallocated_cents"] == 99_999 - 3 * 4_599
    rest = payments.allocate_payment(store, ACTOR, "PAY-1")
    assert rest["unallocated_cents"] == 99_999 - 4 * 4_599
    assert invoices.get_invoice(store, "INV-1")["status"] == "paid"
    listed = payments.list_payments(store, customer_code="ACME")
    assert listed[0]["unallocated_cents"] == 99_999 - 4 * 4_599
