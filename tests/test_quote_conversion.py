"""Quotation conversion report: win rate and won/lost value by
customer, with expired sent quotes counting as lost."""

from meltmark import quote_conversion
from meltmark.store import Store
from seed import raw_customer


def _quote(
    store: Store,
    code: str,
    customer_id: int,
    status: str,
    valid_until: str,
    value_cents: int,
) -> None:
    quote_id = store.conn.execute(
        "INSERT INTO quotations (code, customer_id, status, valid_until, "
        "lead_time_days, created_at) VALUES "
        "(?, ?, ?, ?, 21, '2026-01-01T00:00:00+00:00')",
        (code, customer_id, status, valid_until),
    ).lastrowid
    store.conn.execute(
        "INSERT INTO quote_lines (quote_id, line_no, part_number, alloy_id, "
        "quantity, casting_weight_g, unit_price_cents, tooling_charge_cents) "
        "VALUES (?, 1, 'P-1', 1, 10, 5000, ?, 5000)",
        (quote_id, (value_cents - 5000) // 10),
    )


def _seed(store: Store) -> None:
    raw_customer(store)
    store.conn.execute(
        "INSERT INTO customers (code, name, created_at) "
        "VALUES ('CUST-2', 'Beta', '2026-01-01T00:00:00+00:00')"
    )
    _quote(store, "Q-WON", 1, "accepted", "2027-03-01", 105_000)
    _quote(store, "Q-LOST", 1, "rejected", "2027-03-01", 55_000)
    _quote(store, "Q-STALE", 1, "sent", "2027-01-15", 35_000)
    _quote(store, "Q-OPEN", 1, "sent", "2027-03-01", 25_000)
    _quote(store, "Q-DRAFT", 1, "draft", "2027-03-01", 15_000)
    _quote(store, "Q-DEAD", 2, "expired", "2027-01-01", 45_000)
    _quote(store, "Q-VOID", 2, "cancelled", "2027-03-01", 65_000)
    store.conn.commit()


def test_conversion_by_customer(store: Store) -> None:
    _seed(store)
    report = quote_conversion.quote_conversion(store, as_of="2027-02-01")
    assert report["as_of"] == "2027-02-01"
    beta, acme = report["customers"]
    assert beta["customer_code"] == "CUST-2"
    assert beta["sent"] == 1
    assert beta["expired"] == 1
    assert beta["lost_value_cents"] == 45_000
    assert beta["win_rate_bp"] == 0
    assert acme["customer_code"] == "CUST-1"
    assert acme["sent"] == 4
    assert acme["accepted"] == 1
    assert acme["rejected"] == 1
    assert acme["expired"] == 1
    assert acme["open"] == 1
    assert acme["won_value_cents"] == 105_000
    assert acme["lost_value_cents"] == 90_000
    assert acme["win_rate_bp"] == 3333


def test_open_only_customer_has_no_win_rate(store: Store) -> None:
    raw_customer(store)
    _quote(store, "Q-OPEN", 1, "sent", "2027-03-01", 25_000)
    store.conn.commit()
    report = quote_conversion.quote_conversion(store, as_of="2027-02-01")
    assert report["customers"][0]["open"] == 1
    assert report["customers"][0]["win_rate_bp"] is None


def test_empty_store(store: Store) -> None:
    report = quote_conversion.quote_conversion(store, as_of="2027-02-01")
    assert report["customers"] == []
