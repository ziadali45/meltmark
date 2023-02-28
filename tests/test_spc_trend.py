import pytest

from meltmark import spc, spc_stats, spc_trend
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _rising(store: Store) -> None:
    seed_foundry(store)
    spc.create_series(store, ACTOR, "SPC-R", "Rising hardness", "hardness", unit="HB")
    for index, value in enumerate((100, 200, 300, 400, 500, 600), start=1):
        spc_stats.record_point(
            store,
            ACTOR,
            f"PT-{index}",
            "SPC-R",
            value,
            f"2026-12-{index:02d}T08:00:00+00:00",
        )


def test_drift_halves_slope_and_recent(store: Store) -> None:
    _rising(store)
    result = spc_trend.drift(store, "SPC-R", recent=3)
    assert result["points"] == 6
    assert result["first_half_mean_milli"] == "200.0000"
    assert result["second_half_mean_milli"] == "500.0000"
    assert result["shift_milli"] == "300.0000"
    assert result["slope_milli_per_point"] == "100.0000"
    assert result["overall_mean_milli"] == "350.0000"
    assert result["recent_mean_milli"] == "500.0000"
    assert result["recent_points"] == 3
    assert result["direction"] == "rising"
    assert result["drift"] == "rated"
    with pytest.raises(ValidationError, match="recent window"):
        spc_trend.drift(store, "SPC-R", recent=0)


def test_drift_unrated_with_few_points(store: Store) -> None:
    seed_foundry(store)
    spc.create_series(store, ACTOR, "SPC-F", "Few points", "other")
    spc_stats.record_point(store, ACTOR, "PT-1", "SPC-F", 100, "2026-12-01T08:00:00+00:00")
    result = spc_trend.drift(store, "SPC-F")
    assert result["points"] == 1
    assert result["drift"] == "fewer than four points; no drift rated"
    assert "shift_milli" not in result


def test_drift_report_orders_by_shift(store: Store) -> None:
    _rising(store)
    spc.create_series(store, ACTOR, "SPC-F", "Flat series", "hardness", unit="HB")
    for index in range(1, 5):
        spc_stats.record_point(
            store,
            ACTOR,
            f"PF-{index}",
            "SPC-F",
            500,
            f"2026-12-{index:02d}T09:00:00+00:00",
        )
    report = spc_trend.drift_report(store, kind="hardness")
    assert report["series_count"] == 2
    assert [row["series_code"] for row in report["series"]] == ["SPC-R", "SPC-F"]
    assert report["series"][1]["direction"] == "flat"
    assert report["series"][1]["shift_milli"] == "0.0000"
