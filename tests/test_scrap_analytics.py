"""Scrap analytics: reason/step profiles and lot
concentration over recorded scrap events."""

from meltmark import scrap_analytics
from meltmark.store import Store
from seed import raw_customer


def _seed(store: Store) -> None:
    raw_customer(store)
    for mold_id, code in enumerate(("LOT-1", "LOT-2"), start=1):
        store.conn.execute(
            "INSERT INTO lots (code, mold_id, order_id, quantity_good, created_at) "
            "VALUES (?, ?, 1, 100, '2026-01-01T00:00:00+00:00')",
            (code, mold_id),
        )
    events = [
        (1, 30, "porosity", "shakeout"),
        (1, 10, "porosity", ""),
        (2, 5, "misrun", "pouring"),
    ]
    for lot_id, quantity, reason, step in events:
        store.conn.execute(
            "INSERT INTO scrap_events (lot_id, quantity, reason_code, step, actor, "
            "created_at) VALUES (?, ?, ?, ?, 'test', '2026-01-02T00:00:00+00:00')",
            (lot_id, quantity, reason, step),
        )
    store.conn.commit()


def test_reason_and_step_profiles(store: Store) -> None:
    _seed(store)
    reasons = scrap_analytics.reason_profiles(store)
    assert reasons[0]["reason_code"] == "porosity"
    assert reasons[0]["quantity"] == 40
    assert reasons[0]["share_bp"] == 8888
    steps = scrap_analytics.step_profiles(store)
    assert {s["step"] for s in steps} == {"shakeout", "unrecorded", "pouring"}


def test_lot_concentration(store: Store) -> None:
    _seed(store)
    lots = scrap_analytics.lot_profiles(store)
    assert lots[0]["lot_code"] == "LOT-1"
    assert lots[0]["dominant_reason"] == "porosity"
    report = scrap_analytics.report(store)
    assert report["total_quantity"] == 45
    assert report["lot_specific"] is True
    assert report["worst_reason"] == "porosity"


def test_empty_scrap(store: Store) -> None:
    report = scrap_analytics.report(store)
    assert report["total_quantity"] == 0
    assert report["worst_reason"] is None
    assert report["lot_specific"] is False
