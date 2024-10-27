"""Thermal analysis: the liquidus arrest is the slowest-cooling
segment, judged against the recorded window."""

from pathlib import Path

import pytest

from meltmark import thermal
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _sample(store: Store, code: str = "CS-1") -> None:
    thermal.create_sample(
        store, ACTOR, code, sampled_on="2027-01-10", heat_code="H-1",
        alloy_code="GJL250", liquidus_min_c=1_130, liquidus_max_c=1_170,
    )  # fmt: skip


def _curve(store: Store, temps: list[int]) -> None:
    for index, temp in enumerate(temps):
        thermal.record_point(store, ACTOR, f"CP-{index}", "CS-1", index * 30, temp)


def test_liquidus_arrest_and_window_verdict(foundry: Store) -> None:
    _sample(foundry)
    # Fast drop, slow arrest at 1150, then fast again.
    _curve(foundry, [1_350, 1_250, 1_160, 1_150, 1_148, 1_100, 1_020])
    sample = thermal.get_sample(foundry, "CS-1")
    assert sample["duration_s"] == 180
    assert sample["cooling_rate_milli_c_min"] == 110_000
    analysed = thermal.analyse_sample(foundry, ACTOR, "CS-1")
    assert analysed["liquidus_c"] == 1_150
    assert analysed["verdict"] == "in_window"
    with pytest.raises(ConflictError, match="points are closed"):
        thermal.record_point(foundry, ACTOR, "CP-9", "CS-1", 210, 900)


def test_below_window_verdict(foundry: Store) -> None:
    _sample(foundry)
    _curve(foundry, [1_300, 1_200, 1_110, 1_108, 1_050])
    analysed = thermal.analyse_sample(foundry, ACTOR, "CS-1")
    assert analysed["liquidus_c"] == 1_110
    assert analysed["verdict"] == "below_window"


def test_points_must_advance_and_analysis_needs_three(foundry: Store) -> None:
    _sample(foundry)
    thermal.record_point(foundry, ACTOR, "CP-0", "CS-1", 30, 1_300)
    with pytest.raises(ValidationError, match="does not advance"):
        thermal.record_point(foundry, ACTOR, "CP-1", "CS-1", 30, 1_250)
    with pytest.raises(ConflictError, match="at least 3"):
        thermal.analyse_sample(foundry, ACTOR, "CS-1")
    with pytest.raises(ValidationError, match="temperature must be"):
        thermal.record_point(foundry, ACTOR, "CP-1", "CS-1", 60, 2_500)


def test_report_in_window_share(foundry: Store) -> None:
    _sample(foundry)
    _curve(foundry, [1_350, 1_250, 1_160, 1_150, 1_148, 1_100])
    thermal.analyse_sample(foundry, ACTOR, "CS-1")
    report = thermal.thermal_report(foundry)
    assert report["analysed"] == 1
    assert report["in_window_bp"] == 10_000
    assert report["by_alloy"] == [{"alloy_code": "GJL250", "samples": 1, "avg_liquidus_c": 1_150}]
    assert [s["code"] for s in thermal.list_samples(foundry, heat_code="H-1")] == ["CS-1"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _sample(foundry)
    _curve(foundry, [1_350, 1_250, 1_160, 1_150, 1_148, 1_100])
    thermal.analyse_sample(foundry, ACTOR, "CS-1")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        restored = thermal.get_sample(fresh, "CS-1")
        assert restored["liquidus_c"] == 1_150
        assert restored["heat_code"] == "H-1"
        assert restored["point_count"] == 6
    finally:
        fresh.close()
