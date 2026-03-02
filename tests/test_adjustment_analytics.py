"""Adjustment analytics: net versus gross movement,
shrinkage and repeat items."""

from meltmark import adjustment_analytics
from meltmark.store import Store


def _adjust(store: Store, code: str, item: str, delta: int, reason: str) -> None:
    store.conn.execute(
        "INSERT INTO inventory_adjustments (code, item_kind, item_code, "
        "delta_qty, reason, approved_by, actor, created_at) VALUES "
        "(?, 'material', ?, ?, ?, 'boss', 'test', '2026-01-01T00:00:00+00:00')",
        (code, item, delta, reason),
    )
    store.conn.commit()


def test_net_gross_and_shrinkage(store: Store) -> None:
    _adjust(store, "ADJ-1", "MAT-1", -10, "damage")
    _adjust(store, "ADJ-2", "MAT-1", 4, "count_correction")
    _adjust(store, "ADJ-3", "MAT-1", -2, "damage")
    report = adjustment_analytics.report(store)
    assert report["net_qty"] == -8
    assert report["gross_qty"] == 16
    assert report["shrinkage_qty"] == 12
    assert report["repeat_items"] == ["MAT-1"]


def test_reason_profiles(store: Store) -> None:
    _adjust(store, "ADJ-1", "MAT-1", -10, "damage")
    _adjust(store, "ADJ-2", "MAT-2", -1, "damage")
    profiles = adjustment_analytics.reason_profiles(store)
    assert profiles[0]["reason"] == "damage"
    assert profiles[0]["items"] == ["MAT-1", "MAT-2"]
