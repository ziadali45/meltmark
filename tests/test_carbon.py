"""Carbon accounting: dated factors price recorded energy, unpriced
asset kinds are named, targets judge intensity per good tonne."""

from pathlib import Path

import pytest

from meltmark import carbon, carbon_report, energy
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def test_period_report_prices_energy(melted: Store) -> None:
    carbon.set_factor(melted, ACTOR, "EF-1", "furnace", "grid", 400, "2027-01-01")
    energy.record_energy(melted, ACTOR, "heat", "H-1", 1_000_000, at="2027-01-15T08:00:00+02:00")
    carbon.set_target(melted, ACTOR, "CT-1", "2027-01", 500)
    report = carbon_report.period_report(melted, "2027-01")
    assert report["total_co2_kg"] == 400
    assert report["by_asset_kind"][0]["asset_kind"] == "furnace"
    assert report["unpriced_asset_kinds"] == []
    assert report["target_kg_per_tonne"] == 500


def test_unpriced_and_factor_dating(melted: Store) -> None:
    energy.record_energy(melted, ACTOR, "heat", "H-1", 500_000, at="2027-01-10T08:00:00+02:00")
    report = carbon_report.period_report(melted, "2027-01")
    assert report["unpriced_asset_kinds"] == [{"asset_kind": "furnace", "milli_kwh": 500_000}]
    assert report["total_co2_kg"] == 0
    carbon.set_factor(melted, ACTOR, "EF-2", "furnace", "grid", 400, "2027-02-01")
    report = carbon_report.period_report(melted, "2027-01")
    assert report["unpriced_asset_kinds"] != []
    with pytest.raises(ValidationError, match="YYYY-MM"):
        carbon_report.period_report(melted, "2027-13")


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    carbon.set_factor(foundry, ACTOR, "EF-1", "furnace", "natural_gas", 183, "2027-01-01")
    carbon.set_target(foundry, ACTOR, "CT-1", "2027-01", 450)
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        factors = carbon.list_factors(fresh, "furnace")
        assert factors[0]["factor_g_per_kwh"] == 183
        report = carbon_report.period_report(fresh, "2027-01")
        assert report["target_kg_per_tonne"] == 450
    finally:
        fresh.close()
