"""Payment analytics: method mix and unallocated cash."""

from meltmark import payment_analytics
from meltmark.store import Store


def _seed(store: Store) -> None:
    store.conn.execute("PRAGMA foreign_keys = OFF")
    store.conn.execute(
        "INSERT INTO customers (code, name, created_at) "
        "VALUES ('CUST-1', 'Acme', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO payments (code, customer_id, amount_cents, method, "
        "reference, received_at, created_at) VALUES "
        "('PAY-1', 1, 10000, 'bank_transfer', 'REF-1', '2026-01-01', "
        "'2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO payments (code, customer_id, amount_cents, method, "
        "reference, received_at, created_at) VALUES "
        "('PAY-2', 1, 5000, 'card', '', '2026-01-02', "
        "'2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO payment_allocations (payment_id, invoice_id, "
        "amount_cents) VALUES (1, 1, 10000)"
    )
    store.conn.commit()


def test_unallocated_cash(store: Store) -> None:
    _seed(store)
    report = payment_analytics.report(store)
    assert report["amount_cents"] == 15000
    assert report["unallocated"] == ["PAY-2"]
    assert report["unallocated_cents"] == 5000
    assert report["without_reference"] == ["PAY-2"]


def test_method_profiles(store: Store) -> None:
    _seed(store)
    profiles = payment_analytics.method_profiles(store)
    assert profiles[0]["method"] == "bank_transfer"
    assert profiles[0]["share_bp"] == 6666
