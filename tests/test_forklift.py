"""Forklift pre-shift inspections: one critical finding takes
the truck out of service; the full checklist must be recorded."""

from pathlib import Path

import pytest

from meltmark import forklift, specs
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _inspection(store: Store) -> None:
    forklift.create_inspection(
        store,
        ACTOR,
        "FK-1",
        "FL-3",
        "op-4",
        shift="days",
        hour_meter=8120,
        inspected_on="2027-01-01",
    )


def _checklist(store: Store, overrides: dict[str, str] | None = None) -> None:
    states = overrides or {}
    for index, part in enumerate(specs.FORKLIFT_COMPONENTS):
        forklift.record_finding(store, ACTOR, f"FF-{index}", "FK-1", part, states.get(part, "ok"))


def test_forklift_clean_checklist_is_fit(foundry: Store) -> None:
    _inspection(foundry)
    _checklist(foundry)
    reported = forklift.report_inspection(foundry, ACTOR, "FK-1")
    assert reported["verdict"] == "fit"
    assert reported["unchecked_components"] == []


def test_forklift_critical_finding_stops_truck(foundry: Store) -> None:
    _inspection(foundry)
    _checklist(foundry, {"brakes": "critical", "horn": "defect"})
    reported = forklift.report_inspection(foundry, ACTOR, "FK-1")
    assert reported["verdict"] == "out_of_service"
    assert reported["critical_components"] == ["brakes"]
    report = forklift.forklift_report(foundry)
    assert [row["truck"] for row in report["trucks_out_of_service"]] == ["FL-3"]
    assert report["defects_by_component"][0]["component"] in ("brakes", "horn")


def test_forklift_defect_schedules_repair(foundry: Store) -> None:
    _inspection(foundry)
    _checklist(foundry, {"lights": "defect"})
    reported = forklift.report_inspection(foundry, ACTOR, "FK-1")
    assert reported["verdict"] == "repair_scheduled"
    assert reported["defect_components"] == ["lights"]


def test_forklift_report_needs_full_checklist(foundry: Store) -> None:
    _inspection(foundry)
    forklift.record_finding(foundry, ACTOR, "FF-0", "FK-1", "forks", "ok")
    with pytest.raises(ConflictError, match="checklist incomplete: mast_chains"):
        forklift.report_inspection(foundry, ACTOR, "FK-1")
    with pytest.raises(ConflictError, match="already records forks"):
        forklift.record_finding(foundry, ACTOR, "FF-1", "FK-1", "forks", "defect")


def test_forklift_report_latest_by_truck(foundry: Store) -> None:
    _inspection(foundry)
    _checklist(foundry)
    forklift.report_inspection(foundry, ACTOR, "FK-1")
    report = forklift.forklift_report(foundry, as_of="2027-01-02")
    assert report["reported"] == 1
    assert report["latest_by_truck"][0]["verdict"] == "fit"
    assert [i["code"] for i in forklift.list_inspections(foundry, truck="FL-3")] == ["FK-1"]


def test_forklift_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _inspection(foundry)
    _checklist(foundry, {"seatbelt": "critical"})
    forklift.report_inspection(foundry, ACTOR, "FK-1")
    with restored(foundry, tmp_path) as fresh:
        inspection = forklift.get_inspection(fresh, "FK-1")
        assert inspection["verdict"] == "out_of_service"
        assert inspection["hour_meter"] == 8120
        assert len(inspection["findings"]) == len(specs.FORKLIFT_COMPONENTS)
