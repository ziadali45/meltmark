"""Dust-collector inspections: the pressure band and component
findings together decide the verdict."""

from pathlib import Path

import pytest

from meltmark import dust
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _inspection(store: Store, pressure_pa: int) -> None:
    dust.create_inspection(
        store,
        ACTOR,
        "DUST-1",
        "BH-2",
        pressure_pa,
        area="shakeout bay",
        inlet_temp_c=85,
        inspected_on="2027-01-01",
    )


def _findings(store: Store, bags: str = "ok", fan: str = "ok") -> None:
    dust.record_finding(store, ACTOR, "DF-1", "DUST-1", "bags", bags)
    dust.record_finding(store, ACTOR, "DF-2", "DUST-1", "fan", fan)


def test_dust_pressure_bands(foundry: Store) -> None:
    assert dust.pressure_band(420) == "low"
    assert dust.pressure_band(1200) == "normal"
    assert dust.pressure_band(2100) == "high"
    assert dust.pressure_band(2900) == "critical"
    _inspection(foundry, 1200)
    _findings(foundry)
    assert dust.report_inspection(foundry, ACTOR, "DUST-1")["verdict"] == "normal"


def test_dust_damaged_bags_need_action(foundry: Store) -> None:
    _inspection(foundry, 420)
    _findings(foundry, bags="damaged")
    reported = dust.report_inspection(foundry, ACTOR, "DUST-1")
    assert reported["pressure_band"] == "low"
    assert reported["verdict"] == "action_required"
    assert reported["damaged_components"] == ["bags"]


def test_dust_high_pressure_goes_on_watch(foundry: Store) -> None:
    _inspection(foundry, 2100)
    _findings(foundry, bags="worn")
    reported = dust.report_inspection(foundry, ACTOR, "DUST-1")
    assert reported["verdict"] == "watch"
    assert reported["worn_components"] == ["bags"]


def test_dust_report_needs_bags_and_fan(foundry: Store) -> None:
    _inspection(foundry, 1200)
    dust.record_finding(foundry, ACTOR, "DF-1", "DUST-1", "bags", "ok")
    with pytest.raises(ConflictError, match="missing for: fan"):
        dust.report_inspection(foundry, ACTOR, "DUST-1")
    with pytest.raises(ConflictError, match="already records bags"):
        dust.record_finding(foundry, ACTOR, "DF-2", "DUST-1", "bags", "worn")


def test_dust_report_lists_overdue_units(foundry: Store) -> None:
    _inspection(foundry, 1200)
    _findings(foundry)
    dust.report_inspection(foundry, ACTOR, "DUST-1")
    report = dust.dust_report(foundry, as_of="2027-03-01")
    assert report["reported"] == 1
    assert [row["unit"] for row in report["latest_by_unit"]] == ["BH-2"]
    assert [row["unit"] for row in report["overdue_units"]] == ["BH-2"]
    assert [i["code"] for i in dust.list_inspections(foundry, unit="BH-2")] == ["DUST-1"]


def test_dust_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _inspection(foundry, 2900)
    _findings(foundry)
    dust.report_inspection(foundry, ACTOR, "DUST-1")
    with restored(foundry, tmp_path) as fresh:
        inspection = dust.get_inspection(fresh, "DUST-1")
        assert inspection["verdict"] == "action_required"
        assert inspection["pressure_band"] == "critical"
        assert len(inspection["findings"]) == 2
