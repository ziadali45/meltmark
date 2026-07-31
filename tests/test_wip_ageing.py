"""WIP lot ageing report: in-route lots bucketed by days
since shakeout, oldest lots named for expediting."""

from meltmark import wip_ageing
from meltmark.store import Store
from seed import raw_customer


def _lot(
    store: Store,
    code: str,
    mold_id: int,
    quantity_good: int,
    created_at: str,
    status: str = "in_route",
) -> None:
    store.conn.execute(
        "INSERT INTO lots (code, mold_id, order_id, quantity_good, status, "
        "created_at) VALUES (?, ?, 1, ?, ?, ?)",
        (code, mold_id, quantity_good, status, created_at),
    )


def test_ageing_buckets(store: Store) -> None:
    raw_customer(store)
    store.conn.execute(
        "INSERT INTO alloys (code, name, family, created_at) "
        "VALUES ('GJL250', 'Grey iron', 'cast_iron', "
        "'2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO orders (code, customer_id, alloy_id, part_number, "
        "quantity, casting_weight_g, unit_price_cents, status, created_at) "
        "VALUES ('ORD-1', 1, 1, 'P-1', 100, 5000, 2000, 'in_production', "
        "'2026-01-01T00:00:00+00:00')"
    )
    _lot(store, "LOT-FRESH", 1, 10, "2027-01-31T00:00:00+00:00")
    _lot(store, "LOT-WEEK", 2, 20, "2027-01-26T00:00:00+00:00")
    _lot(store, "LOT-FORTNIGHT", 3, 30, "2027-01-20T00:00:00+00:00")
    _lot(store, "LOT-MONTH", 4, 40, "2027-01-10T00:00:00+00:00")
    _lot(store, "LOT-STALE", 5, 50, "2026-12-01T00:00:00+00:00")
    _lot(store, "LOT-DONE", 6, 60, "2026-11-01T00:00:00+00:00", "completed")
    store.conn.commit()
    report = wip_ageing.wip_ageing(store, as_of="2027-02-01")
    assert report["wip_lots"] == 5
    buckets = {bucket["bucket"]: bucket for bucket in report["buckets"]}
    assert buckets["0-3 days"]["castings"] == 10
    assert buckets["4-7 days"]["castings"] == 20
    assert buckets["8-14 days"]["castings"] == 30
    assert buckets["15-30 days"]["castings"] == 40
    assert buckets["over 30 days"]["castings"] == 50
    assert report["oldest"][0]["code"] == "LOT-STALE"
    assert report["oldest"][0]["age_days"] == 62
    assert report["oldest"][0]["order_code"] == "ORD-1"
    assert report["oldest"][0]["alloy_code"] == "GJL250"


def test_empty_store(store: Store) -> None:
    report = wip_ageing.wip_ageing(store, as_of="2027-02-01")
    assert report["wip_lots"] == 0
    assert report["oldest"] == []
    assert len(report["buckets"]) == 5
