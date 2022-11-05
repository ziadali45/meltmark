import pytest

from meltmark import heats, safety
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_incident_lifecycle(store: Store) -> None:
    incident = safety.record_incident(
        store,
        ACTOR,
        "INC-1",
        "near_miss",
        "high",
        "Ladle swung over walkway",
        occurred_at="2026-12-20T08:00:00+00:00",
        location="Melt shop",
    )
    assert incident["status"] == "open"
    with pytest.raises(ValidationError, match="corrective action"):
        safety.update_incident(store, ACTOR, "INC-1", "closed")
    safety.update_incident(store, ACTOR, "INC-1", "investigating")
    closed = safety.update_incident(
        store, ACTOR, "INC-1", "closed", corrective_action="Walkway barrier installed"
    )
    assert closed["closed_at"] is not None
    with pytest.raises(ConflictError, match="is closed"):
        safety.update_incident(store, ACTOR, "INC-1", "open")
    assert safety.list_incidents(store, status="closed")[0]["code"] == "INC-1"


def test_permit_states_and_expiry_alerts(store: Store) -> None:
    safety.create_permit(
        store, ACTOR, "PER-1", "Stack emissions", "environmental", "2026-01-01", "2026-12-31"
    )
    safety.create_permit(
        store, ACTOR, "PER-2", "Hot work bay 2", "hot_work", "2025-01-01", "2025-12-31"
    )
    permits = {p["code"]: p["state"] for p in safety.list_permits(store, as_of="2026-12-25")}
    assert permits == {"PER-1": "expiring_soon", "PER-2": "expired"}
    report = safety.safety_report(store, as_of="2026-12-25")
    assert report["permits_expired"] == ["PER-2"]
    assert report["permits_expiring_soon"] == ["PER-1"]
    with pytest.raises(ValidationError, match="expiry is before"):
        safety.create_permit(store, ACTOR, "PER-3", "Bad", "other", "2027-01-01", "2026-01-01")


def test_expired_furnace_permit_blocks_melting(foundry: Store) -> None:
    safety.create_permit(
        foundry,
        ACTOR,
        "PER-F1",
        "Furnace F1 operating permit",
        "environmental",
        "2025-01-01",
        "2025-12-31",
        asset_kind="furnace",
        asset_code="F1",
    )
    with pytest.raises(ConflictError, match="is expired; melting is blocked"):
        heats.transition(foundry, ACTOR, "H-1", "melted")
    safety.set_permit_status(foundry, ACTOR, "PER-F1", "revoked")
    with pytest.raises(ConflictError, match="is revoked; melting is blocked"):
        heats.transition(foundry, ACTOR, "H-1", "melted")


def test_emissions_against_limit(store: Store) -> None:
    safety.create_permit(
        store, ACTOR, "PER-1", "Stack", "environmental", "2026-01-01", "2027-12-31"
    )
    within = safety.record_emissions(
        store, ACTOR, "EM-1", "particulates", 42_500, 50_000, permit_code="PER-1"
    )
    assert within["verdict"] == "within_limit"
    assert within["headroom_milli"] == 7_500
    assert within["of_limit_bp"] == 8_500
    over = safety.record_emissions(store, ACTOR, "EM-2", "particulates", 61_000, 50_000)
    assert over["verdict"] == "over_limit"
    report = safety.safety_report(store, as_of="2026-12-25")
    assert report["emissions_readings"] == 2
    assert report["emissions_over_limit"] == 1


def test_equipment_inspections_overdue_and_failed(store: Store) -> None:
    safety.schedule_inspection(store, ACTOR, "EI-1", "ppe", "RESP-SET-1", "2026-12-20")
    safety.schedule_inspection(store, ACTOR, "EI-2", "lifting", "SLING-7", "2027-01-15")
    safety.schedule_inspection(store, ACTOR, "EI-3", "fire", "EXT-3", "2026-12-01")
    safety.complete_inspection(
        store, ACTOR, "EI-3", "fail", inspected_on="2026-12-02", inspector="sam"
    )
    overdue = safety.list_inspections(store, as_of="2026-12-25", overdue_only=True)
    assert [i["code"] for i in overdue] == ["EI-1"]
    assert overdue[0]["days_overdue"] == 5
    report = safety.safety_report(store, as_of="2026-12-25")
    assert report["inspections_overdue"] == ["EI-1"]
    assert report["inspections_failed"][0]["code"] == "EI-3"
    with pytest.raises(ConflictError, match="already completed"):
        safety.complete_inspection(store, ACTOR, "EI-3", "pass")
