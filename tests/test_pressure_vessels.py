"""Pressure vessels: corrosion rate and remaining life
arithmetic, condemned walls, examination clocks, bundle."""

from pathlib import Path

import pytest

from meltmark import pressure_vessels
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _vessel(store: Store, code: str = "PV-1") -> None:
    pressure_vessels.create_vessel(
        store,
        ACTOR,
        code,
        "Compressor house",
        "air_receiver",
        1000,
        12_000,
        8_000,
        commissioned_on="2016-01-01",
    )


def test_rate_and_life_arithmetic() -> None:
    rate = pressure_vessels.corrosion_rate_milli_mm_year(12_000, 10_000, "2016-01-01", "2026-01-01")
    assert rate == 200
    assert pressure_vessels.remaining_life_milli_years(10_000, 8_000, rate) == 10_000
    assert pressure_vessels.remaining_life_milli_years(10_000, 8_000, 0) is None
    assert (
        pressure_vessels.corrosion_rate_milli_mm_year(12_000, 12_000, "2026-01-01", "2026-01-01")
        is None
    )


def test_readings_drive_decoration(foundry: Store) -> None:
    _vessel(foundry)
    pressure_vessels.record_reading(
        foundry, ACTOR, "RD-1", "PV-1", 10_400, point="shell", measured_on="2026-01-01"
    )
    vessel = pressure_vessels.record_reading(
        foundry, ACTOR, "RD-2", "PV-1", 10_000, point="dished end", measured_on="2026-01-01"
    )
    assert vessel["thinnest_milli_mm"] == 10_000
    assert vessel["corrosion_rate_milli_mm_year"] == 200
    assert vessel["remaining_life_milli_years"] == 10_000
    assert vessel["condemned"] is False


def test_condemned_at_minimum_and_retired_refusals(foundry: Store) -> None:
    _vessel(foundry)
    vessel = pressure_vessels.record_reading(foundry, ACTOR, "RD-1", "PV-1", 8_000)
    assert vessel["condemned"] is True
    with pytest.raises(ValidationError, match="must exceed the minimum"):
        pressure_vessels.create_vessel(foundry, ACTOR, "PV-2", "Yard", "boiler", 1000, 8_000, 8_000)
    pressure_vessels.set_vessel_status(foundry, ACTOR, "PV-1", "retired")
    with pytest.raises(ConflictError, match="is retired"):
        pressure_vessels.record_examination(foundry, ACTOR, "EX-1", "PV-1", "visual", "pass")


def test_report_and_examination_clock(foundry: Store) -> None:
    _vessel(foundry)
    _vessel(foundry, "PV-2")
    pressure_vessels.record_reading(foundry, ACTOR, "RD-1", "PV-1", 9_000, measured_on="2026-01-01")
    pressure_vessels.record_examination(
        foundry,
        ACTOR,
        "EX-1",
        "PV-1",
        "ultrasonic",
        "conditional",
        cost_cents=90_000,
        examined_on="2026-01-02",
    )
    vessel = pressure_vessels.get_vessel(foundry, "PV-1")
    # Rate 300 milli-mm/year, margin 1000, life 3.33 years;
    # half-life interval is about 608 days from examination.
    assert vessel["corrosion_rate_milli_mm_year"] == 300
    assert pressure_vessels.next_examination_due(vessel) == "2027-09-02"
    report = pressure_vessels.report(foundry, as_of="2026-06-01")
    assert report["short_remaining_life"] == ["PV-1"]
    assert report["never_measured"] == ["PV-2"]
    assert report["examination_overdue"] == ["PV-2"]
    assert report["examination_cost_cents"] == 90_000
    assert report["fastest_corrosion"] == [{"code": "PV-1", "rate_milli_mm_year": 300}]


def test_vessel_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _vessel(foundry)
    pressure_vessels.record_reading(foundry, ACTOR, "RD-1", "PV-1", 10_000)
    with restored(foundry, tmp_path) as fresh:
        vessel = pressure_vessels.get_vessel(fresh, "PV-1")
        assert vessel["thinnest_milli_mm"] == 10_000
        assert vessel["readings"][0]["point"] == ""
