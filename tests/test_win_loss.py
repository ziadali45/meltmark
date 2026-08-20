"""Win/loss analytics: decided-quote win rates by count and
value, lead-time and value bands, customer profiles."""

from meltmark import win_loss
from meltmark.store import Store


def _seed_base(store: Store) -> tuple[int, int]:
    customer = store.conn.execute(
        "INSERT INTO customers (code, name, created_at) "
        "VALUES ('CUST-1', 'Customer One', '2026-01-01T00:00:00+00:00')"
    ).lastrowid
    alloy = store.conn.execute(
        "INSERT INTO alloys (code, name, family, created_at) "
        "VALUES ('GJL250', 'Grey iron', 'cast_iron', '2026-01-01T00:00:00+00:00')"
    ).lastrowid
    store.conn.commit()
    return int(customer or 0), int(alloy or 0)


def _quote(
    store: Store,
    code: str,
    customer_id: int,
    alloy_id: int,
    status: str,
    lead_time_days: int,
    value_cents: int,
    decided_at: str | None = None,
) -> None:
    quote_id = store.conn.execute(
        "INSERT INTO quotations (code, customer_id, status, valid_until, "
        "lead_time_days, decided_at, created_at) VALUES "
        "(?, ?, ?, '2026-03-01', ?, ?, '2026-01-01T00:00:00+00:00')",
        (code, customer_id, status, lead_time_days, decided_at),
    ).lastrowid
    store.conn.execute(
        "INSERT INTO quote_lines (quote_id, line_no, part_number, alloy_id, "
        "quantity, casting_weight_g, unit_price_cents) "
        "VALUES (?, 1, 'P-1', ?, 10, 5000, ?)",
        (quote_id, alloy_id, value_cents // 10),
    )
    store.conn.commit()


def test_bands() -> None:
    assert win_loss.lead_time_band(14) == "up_to_2_weeks"
    assert win_loss.lead_time_band(15) == "3_to_6_weeks"
    assert win_loss.lead_time_band(90) == "over_12_weeks"
    assert win_loss.value_band(50_000) == "under_1k"
    assert win_loss.value_band(500_000) == "1k_to_10k"
    assert win_loss.value_band(50_000_000) == "over_100k"


def test_win_rates_count_and_value(store: Store) -> None:
    customer, alloy = _seed_base(store)
    _quote(store, "Q-1", customer, alloy, "accepted", 21, 1_000_000, "2026-01-11")
    _quote(store, "Q-2", customer, alloy, "rejected", 21, 3_000_000, "2026-01-21")
    _quote(store, "Q-3", customer, alloy, "sent", 21, 500_000)
    rows = win_loss.quote_rows(store)
    assert win_loss.win_rate_bp(rows) == 5000
    assert win_loss.value_win_rate_bp(rows) == 2500
    report = win_loss.report(store)
    assert report["decided"] == 2
    assert report["mean_decision_days"] == 15
    assert report["open_pipeline_value_cents"] == 500_000


def test_customer_profiles_and_never_won(store: Store) -> None:
    customer, alloy = _seed_base(store)
    for index in range(3):
        _quote(store, f"Q-{index}", customer, alloy, "rejected", 60, 200_000, "2026-02-01")
    profiles = win_loss.customer_profiles(store)
    assert profiles[0]["win_rate_bp"] == 0
    assert profiles[0]["decided"] == 3
    assert win_loss.report(store)["never_won_customers"] == ["CUST-1"]


def test_empty_store(store: Store) -> None:
    report = win_loss.report(store)
    assert report["quotes"] == 0
    assert report["win_rate_bp"] is None
    assert len(report["lead_time_bands"]) == 4
    assert len(report["value_bands"]) == 4
