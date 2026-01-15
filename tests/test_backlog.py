"""Maintenance backlog: open work ageing, overdue orders,
asset profiles and trailing throughput."""

from meltmark import backlog
from meltmark.store import Store


def _order(
    store: Store,
    code: str,
    asset: str,
    kind: str,
    status: str,
    created: str,
    due: str | None = None,
    completed: str | None = None,
) -> None:
    store.conn.execute(
        "INSERT INTO work_orders (code, asset_kind, asset_code, kind, "
        "title, status, due_at, completed_at, created_at) VALUES "
        "(?, 'furnace', ?, ?, 'work', ?, ?, ?, ?)",
        (code, asset, kind, status, due, completed, created),
    )
    store.conn.commit()


def test_age_bands() -> None:
    assert backlog.age_band(7) == "up_to_week"
    assert backlog.age_band(8) == "week_to_month"
    assert backlog.age_band(45) == "month_to_quarter"
    assert backlog.age_band(120) == "over_quarter"


def test_open_orders_age_and_overdue(store: Store) -> None:
    _order(store, "WO-1", "F-1", "preventive", "open", "2026-01-01", due="2026-01-15")
    _order(store, "WO-2", "F-1", "breakdown", "in_progress", "2026-01-25")
    _order(store, "WO-3", "F-2", "preventive", "completed", "2026-01-01", completed="2026-01-10")
    report = backlog.report(store, as_of="2026-01-31")
    assert report["orders"] == 3
    assert report["open"] == 2
    assert report["overdue_codes"] == ["WO-1"]
    assert report["age_bands"]["week_to_month"] == 1
    assert report["age_bands"]["up_to_week"] == 1
    assert report["oldest_open"][0]["code"] == "WO-1"
    assert report["oldest_open"][0]["overdue_days"] == 16


def test_asset_and_kind_profiles(store: Store) -> None:
    _order(store, "WO-1", "F-1", "preventive", "open", "2025-10-01", due="2025-11-01")
    _order(store, "WO-2", "F-1", "inspection", "open", "2026-01-20")
    _order(store, "WO-3", "F-2", "preventive", "open", "2026-01-20")
    assets = backlog.asset_profiles(store, as_of="2026-01-31")
    assert assets[0]["asset_code"] == "F-1"
    assert assets[0]["overdue"] == 1
    kinds = {p["kind"]: p for p in backlog.kind_profiles(store, as_of="2026-01-31")}
    assert kinds["preventive"]["open"] == 2
    assert kinds["preventive"]["overdue"] == 1
    assert kinds["breakdown"]["orders"] == 0


def test_throughput_window(store: Store) -> None:
    _order(store, "WO-1", "F-1", "preventive", "completed", "2026-01-01", completed="2026-01-20")
    _order(store, "WO-2", "F-1", "preventive", "open", "2026-01-15")
    _order(store, "WO-3", "F-1", "preventive", "completed", "2025-01-01", completed="2025-02-01")
    result = backlog.throughput(store, as_of="2026-01-31", window_days=90)
    assert result["arrived"] == 2
    assert result["completed"] == 1
    assert result["completion_ratio_bp"] == 5000
    assert result["net_change"] == 1
