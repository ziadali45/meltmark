"""Degassing: hydrogen verdict bands, maintenance units refuse
treatments, readiness report, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import degassing
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _unit(store: Store) -> None:
    degassing.create_degasser(
        store, ACTOR, "DG-1", "Rotor 1", "rotary_impeller", 150, rotor_rpm=450
    )


def test_hydrogen_verdict_bands() -> None:
    assert degassing.hydrogen_verdict(150, 150) == "ready"
    assert degassing.hydrogen_verdict(150, 180) == "watch"
    assert degassing.hydrogen_verdict(150, 181) == "not_ready"


def test_treatment_records_removal_and_verdict(foundry: Store) -> None:
    _unit(foundry)
    unit = degassing.record_treatment(
        foundry, ACTOR, "DT-1", "DG-1", 12, 320, 140,
        heat_code="H-1", alloy_code="A356", treated_on="2026-12-10",
    )  # fmt: skip
    assert unit["latest_verdict"] == "ready"
    assert unit["mean_removed_milli"] == 180
    assert unit["ready_count"] == 1


def test_maintenance_unit_refuses_treatments(foundry: Store) -> None:
    _unit(foundry)
    degassing.set_degasser_status(foundry, ACTOR, "DG-1", "maintenance")
    with pytest.raises(ConflictError, match="treatments closed"):
        degassing.record_treatment(foundry, ACTOR, "DT-1", "DG-1", 10, 300, 140)


def test_report_lists_not_ready_heats(foundry: Store) -> None:
    _unit(foundry)
    degassing.record_treatment(
        foundry, ACTOR, "DT-1", "DG-1", 12, 320, 140, heat_code="H-1", alloy_code="A356"
    )
    degassing.record_treatment(
        foundry, ACTOR, "DT-2", "DG-1", 8, 320, 210, heat_code="H-2", alloy_code="A356"
    )
    report = degassing.degassing_report(foundry)
    assert report["treatments"] == 2
    assert [entry["heat_code"] for entry in report["not_ready"]] == ["H-2"]
    assert report["by_alloy"] == [{"alloy_code": "A356", "treatments": 2, "ready": 1}]


def test_degassing_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _unit(foundry)
    degassing.record_treatment(
        foundry, ACTOR, "DT-1", "DG-1", 12, 320, 140, heat_code="H-1", alloy_code="A356"
    )
    with restored(foundry, tmp_path) as fresh:
        unit = degassing.get_degasser(fresh, "DG-1")
        assert unit["latest_verdict"] == "ready"
        assert unit["mean_removed_milli"] == 180
