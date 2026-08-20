"""Credit analytics: unreferenced notes and reason value."""

from meltmark import credit_analytics
from meltmark.store import Store


def _seed(store: Store) -> None:
    store.conn.execute(
        "INSERT INTO customers (code, name, created_at) "
        "VALUES ('CUST-1', 'Acme', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO credit_notes (code, customer_id, return_ref, "
        "amount_cents, reason, created_at) VALUES "
        "('CN-1', 1, 'RMA-1', 5000, 'porosity', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO credit_notes (code, customer_id, return_ref, "
        "amount_cents, reason, created_at) VALUES "
        "('CN-2', 1, '', 2000, 'goodwill', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.commit()


def test_unreferenced_notes(store: Store) -> None:
    _seed(store)
    report = credit_analytics.report(store)
    assert report["amount_cents"] == 7000
    assert report["unreferenced"] == ["CN-2"]
    assert report["unreferenced_cents"] == 2000


def test_reason_profiles(store: Store) -> None:
    _seed(store)
    profiles = credit_analytics.reason_profiles(store)
    assert profiles[0]["reason"] == "porosity"
    assert profiles[0]["customers"] == ["CUST-1"]
