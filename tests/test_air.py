"""Compressed air: leak flow estimation, severity bands, priced
annual loss, repair closure and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import air
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _compressor(store: Store) -> None:
    air.create_compressor(
        store,
        ACTOR,
        "AC-1",
        "Compressor 1",
        "rotary_screw",
        75_000,
        12_000,
        7000,
        6500,
        energy_cents_per_kwh=20,
    )


def test_reference_orifice_flow() -> None:
    assert air.estimate_leak_flow(1000, 7000) == 65_000
    assert air.estimate_leak_flow(3000, 7000) == 585_000
    assert air.estimate_leak_flow(1000, 3500) < 65_000


def test_severity_bands() -> None:
    assert air.leak_severity(10_000) == "minor"
    assert air.leak_severity(65_000) == "moderate"
    assert air.leak_severity(200_000) == "major"
    assert air.leak_severity(585_000) == "critical"


def test_annual_cost_pricing() -> None:
    assert air.annual_leak_cost_cents(585_000, 6500, 20) == 456_240
    assert air.annual_leak_cost_cents(585_000, 6500, 20, year_hours=3000) == 228_120


def test_leak_record_derives_flow_and_severity(foundry: Store) -> None:
    _compressor(foundry)
    leak = air.record_leak(
        foundry, ACTOR, "LK-1", "molding line drop", 3000, 7000, "AC-1", "2026-12-20"
    )
    assert leak["flow_litres_min_milli"] == 585_000
    assert leak["severity"] == "critical"
    assert leak["status"] == "open"
    compressor = air.get_compressor(foundry, "AC-1")
    assert compressor["open_leak_count"] == 1
    assert compressor["open_leak_flow_litres_min_milli"] == 585_000


def test_report_prices_open_leaks_worst_first(foundry: Store) -> None:
    _compressor(foundry)
    air.record_leak(foundry, ACTOR, "LK-1", "small", 1000, 7000, "AC-1", "2026-12-20")
    air.record_leak(foundry, ACTOR, "LK-2", "big", 3000, 7000, "AC-1", "2026-12-20")
    air.record_leak(foundry, ACTOR, "LK-3", "unpriced", 2000, 7000, None, "2026-12-20")
    report = air.air_report(foundry)
    assert [row["code"] for row in report["open_leaks_priced"]] == ["LK-2", "LK-1"]
    assert report["open_leaks_unpriced"] == 1
    assert report["annual_leak_cost_cents"] > 456_240


def test_repair_closes_leak_and_refuses_repeat(foundry: Store) -> None:
    _compressor(foundry)
    air.record_leak(foundry, ACTOR, "LK-1", "drop", 1000, 7000, "AC-1", "2026-12-20")
    repaired = air.repair_leak(foundry, ACTOR, "LK-1", "2026-12-22", 15000)
    assert repaired["status"] == "repaired"
    assert repaired["repair_cost_cents"] == 15000
    with pytest.raises(ConflictError, match="already repaired"):
        air.repair_leak(foundry, ACTOR, "LK-1", "2026-12-23", 100)
    report = air.air_report(foundry)
    assert report["open_leaks_priced"] == []


def test_repair_before_found_refused(foundry: Store) -> None:
    air.record_leak(foundry, ACTOR, "LK-1", "drop", 1000, 7000, None, "2026-12-20")
    with pytest.raises(ValidationError, match="before found"):
        air.repair_leak(foundry, ACTOR, "LK-1", "2026-12-19", 100)


def test_reading_and_retired_guards(foundry: Store) -> None:
    _compressor(foundry)
    air.set_compressor_status(foundry, ACTOR, "AC-1", "running")
    result = air.record_reading(
        foundry, ACTOR, "AR-1", "AC-1", 6900, 3000, "2026-12-20", 11_000, 1_800_000
    )
    assert result["reading_count"] == 1
    assert result["latest_reading"]["dew_point_milli_c"] == 3000
    air.set_compressor_status(foundry, ACTOR, "AC-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        air.record_reading(foundry, ACTOR, "AR-2", "AC-1", 6900, 3000)
    with pytest.raises(ConflictError, match="final"):
        air.set_compressor_status(foundry, ACTOR, "AC-1", "running")


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _compressor(foundry)
    air.record_leak(foundry, ACTOR, "LK-1", "drop", 3000, 7000, "AC-1", "2026-12-20")
    air.record_reading(foundry, ACTOR, "AR-1", "AC-1", 6900, 3000, "2026-12-20")
    with restored(foundry, tmp_path) as fresh:
        leak = air.get_leak(fresh, "LK-1")
        assert leak["severity"] == "critical"
        assert leak["compressor_code"] == "AC-1"
        compressor = air.get_compressor(fresh, "AC-1")
        assert compressor["reading_count"] == 1
        assert compressor["open_leak_flow_litres_min_milli"] == 585_000
