"""Order book due-date risk report: live orders bucketed by
days to due date, overdue orders named worst first."""

from meltmark import order_book
from meltmark.store import Store
from seed import raw_customer


def _order(
    store: Store,
    code: str,
    status: str,
    due_date: str | None,
    quantity: int,
) -> None:
    store.conn.execute(
        "INSERT INTO orders (code, customer_id, alloy_id, part_number, "
        "quantity, casting_weight_g, unit_price_cents, due_date, status, "
        "created_at) VALUES (?, 1, 1, 'P-1', ?, 5000, 2000, ?, ?, "
        "'2026-01-01T00:00:00+00:00')",
        (code, quantity, due_date, status),
    )


def test_due_date_buckets(store: Store) -> None:
    raw_customer(store)
    store.conn.execute(
        "INSERT INTO alloys (code, name, family, created_at) "
        "VALUES ('GJL250', 'Grey iron', 'cast_iron', "
        "'2026-01-01T00:00:00+00:00')"
    )
    _order(store, "ORD-LATE", "confirmed", "2027-01-20", 10)
    _order(store, "ORD-SOON", "in_production", "2027-02-05", 20)
    _order(store, "ORD-MONTH", "confirmed", "2027-02-25", 30)
    _order(store, "ORD-FAR", "confirmed", "2027-05-01", 40)
    _order(store, "ORD-NODATE", "in_production", None, 50)
    _order(store, "ORD-DONE", "completed", "2027-01-01", 60)
    store.conn.commit()
    report = order_book.order_book(store, as_of="2027-02-01")
    assert report["live_orders"] == 5
    buckets = {bucket["bucket"]: bucket for bucket in report["buckets"]}
    assert buckets["overdue"]["orders"] == 1
    assert buckets["overdue"]["castings"] == 10
    assert buckets["overdue"]["value_cents"] == 20_000
    assert buckets["due within 7 days"]["castings"] == 20
    assert buckets["due within 30 days"]["castings"] == 30
    assert buckets["due later"]["castings"] == 40
    assert buckets["no due date"]["castings"] == 50
    assert [row["code"] for row in report["overdue"]] == ["ORD-LATE"]
    assert report["overdue"][0]["days_overdue"] == 12
    assert report["overdue"][0]["customer_code"] == "CUST-1"
    assert report["overdue"][0]["alloy_code"] == "GJL250"


def test_empty_store(store: Store) -> None:
    report = order_book.order_book(store, as_of="2027-02-01")
    assert report["live_orders"] == 0
    assert report["overdue"] == []
    assert len(report["buckets"]) == 5
