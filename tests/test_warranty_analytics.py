"""Warranty analytics: confirmation rate, cost per
confirmed unit and failure-mode profiles."""

from meltmark import warranty_analytics
from meltmark.store import Store


def _claim(store: Store, code: str, mode: str, claimed: int, confirmed: int, cost: int) -> None:
    store.conn.execute(
        "INSERT INTO warranty_claims (code, customer_id, part_number, "
        "failure_mode, quantity_claimed, quantity_confirmed, "
        "claim_cost_cents, status, heat_code, reported_on, actor, created_at) "
        "VALUES (?, 1, 'P-1', ?, ?, ?, ?, 'open', 'HEAT-1', '2026-01-01', "
        "'test', '2026-01-01T00:00:00+00:00')",
        (code, mode, claimed, confirmed, cost),
    )
    store.conn.commit()


def _seed(store: Store) -> None:
    store.conn.execute(
        "INSERT INTO customers (code, name, created_at) "
        "VALUES ('CUST-1', 'Acme', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.commit()
    _claim(store, "WAR-1", "cracking", 10, 8, 8000)
    _claim(store, "WAR-2", "porosity", 10, 2, 1000)


def test_confirmation_and_cost(store: Store) -> None:
    _seed(store)
    report = warranty_analytics.report(store, as_of="2026-01-31")
    assert report["claims"] == 2
    assert report["open"] == 2
    assert report["oldest_open_days"] == 30
    assert report["confirmation_bp"] == 5000
    assert report["cost_per_confirmed_cents"] == 900


def test_failure_profiles(store: Store) -> None:
    _seed(store)
    profiles = warranty_analytics.failure_profiles(store)
    assert profiles[0]["failure_mode"] == "cracking"
    assert profiles[0]["confirmation_bp"] == 8000
    assert profiles[0]["heats"] == ["HEAT-1"]


def test_customer_profiles(store: Store) -> None:
    _seed(store)
    store.conn.execute(
        "INSERT INTO customers (code, name, created_at) "
        "VALUES ('CUST-2', 'Beta', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO warranty_claims (code, customer_id, part_number, "
        "failure_mode, quantity_claimed, quantity_confirmed, "
        "claim_cost_cents, status, heat_code, reported_on, closed_on, "
        "actor, created_at) VALUES ('WAR-3', 2, 'P-9', 'cracking', 4, 4, "
        "20000, 'closed', 'HEAT-2', '2026-01-05', '2026-01-20', 'test', "
        "'2026-01-05T00:00:00+00:00')"
    )
    store.conn.commit()
    profiles = warranty_analytics.customer_profiles(store)
    assert [profile["customer_code"] for profile in profiles] == ["CUST-2", "CUST-1"]
    assert profiles[0]["claims"] == 1
    assert profiles[0]["open"] == 0
    assert profiles[0]["cost_cents"] == 20000
    assert profiles[0]["parts"] == ["P-9"]
    assert profiles[1]["claims"] == 2
    assert profiles[1]["open"] == 2
    assert profiles[1]["parts"] == ["P-1"]
    rows = warranty_analytics.claim_rows(store)
    assert rows[-1]["closed_day"] is not None
    assert rows[0]["closed_day"] is None
