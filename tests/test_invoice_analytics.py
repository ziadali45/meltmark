"""Invoice analytics: collection share and overdue
exposure over billed invoices and allocations."""

from meltmark import invoice_analytics
from meltmark.store import Store
from seed import raw_customer


def _seed(store: Store) -> None:
    raw_customer(store)
    invoices = [
        ("INV-1", "issued", 10000, "2026-01-31"),
        ("INV-2", "issued", 5000, "2026-03-31"),
    ]
    for code, status, total, due in invoices:
        store.conn.execute(
            "INSERT INTO invoices (code, customer_id, shipment_id, status, "
            "subtotal_cents, tax_cents, total_cents, issued_at, due_date, "
            "created_at) VALUES (?, 1, 1, ?, ?, 0, ?, '2026-01-01', ?, "
            "'2026-01-01T00:00:00+00:00')",
            (code, status, total, total, due),
        )
    store.conn.execute(
        "INSERT INTO payment_allocations (payment_id, invoice_id, amount_cents) VALUES (1, 1, 4000)"
    )
    store.conn.commit()


def test_collection_and_overdue(store: Store) -> None:
    _seed(store)
    report = invoice_analytics.report(store, as_of="2026-02-15")
    assert report["billed_cents"] == 15000
    assert report["outstanding_cents"] == 11000
    assert report["collected_bp"] == 2666
    assert report["overdue"] == ["INV-1"]
    assert report["overdue_cents"] == 6000


def test_customer_profile(store: Store) -> None:
    _seed(store)
    customers = invoice_analytics.customer_profiles(store)
    assert customers[0]["customer_code"] == "CUST-1"
    assert customers[0]["invoices"] == 2
    statuses = invoice_analytics.status_profiles(store)
    assert statuses[0]["status"] == "issued"


def test_empty_invoices(store: Store) -> None:
    report = invoice_analytics.report(store, as_of="2026-02-15")
    assert report["invoices"] == 0
    assert report["overdue"] == []
    assert report["collected_bp"] == 0
