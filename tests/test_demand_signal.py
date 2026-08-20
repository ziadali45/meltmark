"""Demand signal: zero-filled monthly intake, smoothing
scored against naive, seasonality and XYZ pattern classes."""

import pytest

from meltmark import alloys, customers, demand_signal, orders
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR


def _base(store: Store) -> None:
    alloys.create_alloy(store, ACTOR, "GJL250", "Grey iron 250", "iron", 1200, 1400)
    customers.create_customer(store, ACTOR, "ACME", "Acme Castings", "ops@acme.example")


def _order(store: Store, code: str, part: str, quantity: int, month: str) -> None:
    orders.create_order(store, ACTOR, code, "ACME", "GJL250", part, quantity, 5000, 12000)
    store.conn.execute(
        "UPDATE orders SET created_at = ? WHERE code = ?", (f"{month}-15T08:00:00+00:00", code)
    )
    store.conn.commit()


def test_series_zero_fills_silent_months(store: Store) -> None:
    _base(store)
    _order(store, "ORD-A", "P-1", 100, "2026-01")
    _order(store, "ORD-B", "P-1", 50, "2026-01")
    _order(store, "ORD-C", "P-2", 80, "2026-04")
    series = demand_signal.monthly_series(store)
    assert [row["quantity"] for row in series] == [150, 0, 0, 80]
    assert [row["orders"] for row in series] == [2, 0, 0, 1]
    part = demand_signal.monthly_series(store, "P-2")
    assert [row["month"] for row in part] == ["2026-04"]


def test_smoothing_and_backtest_arithmetic() -> None:
    assert demand_signal.smooth([100, 100, 100], 3000) == [100_000, 100_000, 100_000]
    assert demand_signal.forecast_next([], 3000) is None
    with pytest.raises(ValidationError, match="alpha"):
        demand_signal.smooth([1], 0)
    noisy = demand_signal.backtest([100, 130, 90, 125, 95, 120], 3000)
    assert noisy["smoothing"]["mape_bp"] < noisy["naive"]["mape_bp"]
    trending = demand_signal.backtest([100, 110, 121, 133], 5000)
    assert trending["smoothing"]["bias_milli"] > 0
    assert trending["smoothing"]["tracking_signal_milli"] > 1000


def test_xyz_classes_by_variability_and_gaps() -> None:
    assert demand_signal.xyz_class([100, 102, 98, 101, 99, 100]) == "X"
    assert demand_signal.xyz_class([50, 150, 60, 140, 55, 145]) == "Y"
    assert demand_signal.xyz_class([0, 0, 300, 0, 0, 280]) == "Z"
    assert demand_signal.xyz_class([]) == "Z"
    assert demand_signal.variability_bp([0, 0]) is None


def test_report_census_and_seasonality(store: Store) -> None:
    _base(store)
    for index, month in enumerate(
        ["2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06"]
    ):
        _order(store, f"ORD-S{index}", "STEADY", 100, month)
    _order(store, "ORD-L1", "LUMPY", 500, "2025-03")
    report = demand_signal.report(store)
    assert report["months"] == 6
    assert report["total_quantity"] == 1100
    assert report["xyz_census"] == {"X": 1, "Y": 0, "Z": 1}
    assert report["erratic_parts"] == ["LUMPY"]
    march = report["seasonality"][2]
    assert march["month"] == 3
    assert march["index_bp"] > 10_000
    assert report["seasonality"][11]["index_bp"] is None
