"""APQP programmes: phase gates refuse open deliverables, conditional
approvals need conditions, launch needs readiness closed, and timing
slippage is measured in days."""

import pytest

from meltmark import apqp
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def _programme(store: Store) -> None:
    apqp.create_programme(
        store, ACTOR, "APQP-1", "BRACKET-9", "ACME", "Bracket launch",
        revision="B", owner="priya", sop_on="2027-03-01",
    )  # fmt: skip


def test_programme_starts_in_planning(store: Store) -> None:
    _programme(store)
    row = apqp.get_programme(store, "APQP-1")
    assert row["phase"] == "planning"
    assert row["phase_index"] == 1
    assert row["deliverables_total"] == 0
    assert [p["code"] for p in apqp.list_programmes(store, customer_code="ACME")] == ["APQP-1"]
    assert apqp.list_programmes(store, phase="launch") == []


def test_programme_validation_and_duplicates(store: Store) -> None:
    _programme(store)
    with pytest.raises(ConflictError):
        _programme(store)
    with pytest.raises(ValidationError):
        apqp.create_programme(store, ACTOR, "APQP-2", "P-1", "ACME", "x", sop_on="soon")
    with pytest.raises(NotFoundError):
        apqp.get_programme(store, "APQP-404")


def test_gate_refuses_open_deliverables(store: Store) -> None:
    _programme(store)
    apqp.add_deliverable(store, ACTOR, "D-1", "APQP-1", "planning", "Voice of customer",
                         owner="priya", due_on="2027-01-10")  # fmt: skip
    with pytest.raises(ConflictError, match="D-1"):
        apqp.record_gate(store, ACTOR, "G-1", "APQP-1", "approved", "quality board")
    assert apqp.get_programme(store, "APQP-1")["phase"] == "planning"


def test_deliverable_lifecycle_and_gate_advance(store: Store) -> None:
    _programme(store)
    apqp.add_deliverable(store, ACTOR, "D-1", "APQP-1", "planning", "Voice of customer")
    started = apqp.start_deliverable(store, ACTOR, "D-1")
    assert started["status"] == "in_progress"
    with pytest.raises(ConflictError):
        apqp.start_deliverable(store, ACTOR, "D-1")
    closed = apqp.close_deliverable(store, ACTOR, "D-1", "complete", "survey filed",
                                    completed_on="2027-01-05")  # fmt: skip
    assert closed["completed_on"] == "2027-01-05"
    with pytest.raises(ConflictError):
        apqp.close_deliverable(store, ACTOR, "D-1", "waived", "again")
    gate = apqp.record_gate(store, ACTOR, "G-1", "APQP-1", "approved", "quality board",
                            reviewed_on="2027-01-06")  # fmt: skip
    assert gate["phase"] == "planning"
    assert gate["programme_phase"] == "product_design"


def test_waived_deliverable_needs_evidence(store: Store) -> None:
    _programme(store)
    apqp.add_deliverable(store, ACTOR, "D-1", "APQP-1", "planning", "Benchmark teardown")
    with pytest.raises(ValidationError):
        apqp.close_deliverable(store, ACTOR, "D-1", "waived", "  ")
    waived = apqp.close_deliverable(store, ACTOR, "D-1", "waived", "customer waived in writing")
    assert waived["status"] == "waived"


def test_conditional_gate_needs_conditions(store: Store) -> None:
    _programme(store)
    with pytest.raises(ConflictError, match="conditions"):
        apqp.record_gate(store, ACTOR, "G-1", "APQP-1", "conditional", "board")
    gate = apqp.record_gate(store, ACTOR, "G-1", "APQP-1", "conditional", "board",
                            conditions="close D-9 by February")  # fmt: skip
    assert gate["conditions"] == "close D-9 by February"
    assert apqp.get_programme(store, "APQP-1")["phase"] == "product_design"


def test_rejected_gate_leaves_phase(store: Store) -> None:
    _programme(store)
    apqp.record_gate(store, ACTOR, "G-1", "APQP-1", "rejected", "board",
                     conditions="redo the timing plan")  # fmt: skip
    assert apqp.get_programme(store, "APQP-1")["phase"] == "planning"
    detail = apqp.programme_detail(store, "APQP-1")
    planning = next(p for p in detail["phases"] if p["phase"] == "planning")
    assert planning["latest_gate"]["decision"] == "rejected"
    assert planning["current"] is True


def test_status_transitions_and_completion_guard(store: Store) -> None:
    _programme(store)
    with pytest.raises(ConflictError):
        apqp.set_programme_status(store, ACTOR, "APQP-1", "completed")
    held = apqp.set_programme_status(store, ACTOR, "APQP-1", "on_hold")
    assert held["status"] == "on_hold"
    with pytest.raises(ConflictError):
        apqp.record_gate(store, ACTOR, "G-1", "APQP-1", "approved", "board")
    resumed = apqp.set_programme_status(store, ACTOR, "APQP-1", "active")
    assert resumed["status"] == "active"
