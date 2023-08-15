"""APQP programmes: phase gates refuse open deliverables, conditional
approvals need conditions, launch needs readiness closed, and timing
slippage is measured in days."""

from pathlib import Path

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


def _advance_to_launch(store: Store) -> None:
    for index, phase in enumerate(("planning", "product_design", "process_design", "validation")):
        apqp.record_gate(store, ACTOR, f"G-{index}", "APQP-1", "approved", "board")
        assert apqp.get_programme(store, "APQP-1")["phase"] != phase


def test_milestone_slippage_measured(store: Store) -> None:
    _programme(store)
    apqp.add_milestone(store, ACTOR, "M-1", "APQP-1", "Tooling kickoff", "2027-01-15")
    assert apqp.get_milestone(store, "M-1")["slippage_days"] is None
    moved = apqp.reforecast_milestone(store, ACTOR, "M-1", "2027-01-29")
    assert moved["slippage_days"] == 14
    landed = apqp.complete_milestone(store, ACTOR, "M-1", actual_on="2027-01-20")
    assert landed["slippage_days"] == 5
    with pytest.raises(ConflictError):
        apqp.reforecast_milestone(store, ACTOR, "M-1", "2027-02-01")
    with pytest.raises(ConflictError):
        apqp.complete_milestone(store, ACTOR, "M-1")


def test_launch_gate_needs_readiness_closed(store: Store) -> None:
    _programme(store)
    _advance_to_launch(store)
    assert apqp.get_programme(store, "APQP-1")["phase"] == "launch"
    apqp.add_readiness_item(store, ACTOR, "R-1", "APQP-1", "tooling", "Pattern proven",
                            owner="toolroom", due_on="2027-02-20")  # fmt: skip
    with pytest.raises(ConflictError, match="readiness"):
        apqp.record_gate(store, ACTOR, "G-L", "APQP-1", "approved", "board")
    closed = apqp.close_readiness_item(store, ACTOR, "R-1", "ready", "trial castings passed")
    assert closed["status"] == "ready"
    with pytest.raises(ConflictError):
        apqp.close_readiness_item(store, ACTOR, "R-1", "waived", "again")
    apqp.record_gate(store, ACTOR, "G-L", "APQP-1", "approved", "board")
    done = apqp.set_programme_status(store, ACTOR, "APQP-1", "completed")
    assert done["status"] == "completed"
    with pytest.raises(ConflictError):
        apqp.add_deliverable(store, ACTOR, "D-LATE", "APQP-1", "launch", "Too late")


def test_readiness_waiver_and_listing(store: Store) -> None:
    _programme(store)
    apqp.add_readiness_item(store, ACTOR, "R-1", "APQP-1", "supply", "Charge material qualified")
    apqp.add_readiness_item(store, ACTOR, "R-2", "APQP-1", "training", "Operators certified")
    apqp.close_readiness_item(store, ACTOR, "R-1", "waived", "existing supplier already approved")
    open_items = apqp.list_readiness(store, "APQP-1", status="open")
    assert [item["code"] for item in open_items] == ["R-2"]
    with pytest.raises(ValidationError):
        apqp.add_readiness_item(store, ACTOR, "R-3", "APQP-1", "catering", "Nope")


def test_report_flags_overdue_and_slipping(store: Store) -> None:
    _programme(store)
    apqp.add_deliverable(store, ACTOR, "D-1", "APQP-1", "planning", "Design review",
                         due_on="2027-01-10")  # fmt: skip
    apqp.add_deliverable(store, ACTOR, "D-2", "APQP-1", "planning", "Feasibility",
                         due_on="2027-01-12")  # fmt: skip
    apqp.close_deliverable(store, ACTOR, "D-2", "complete", "signed")
    apqp.add_milestone(store, ACTOR, "M-1", "APQP-1", "PPAP", "2027-02-01",
                       forecast_on="2027-02-11")  # fmt: skip
    report = apqp.apqp_report(store, as_of="2027-01-20")
    assert [d["code"] for d in report["overdue_deliverables"]] == ["D-1"]
    assert report["slipping_milestones"][0]["slippage_days"] == 10
    assert report["active_by_phase"]["planning"] == 1
    assert report["active_by_phase"]["launch"] == 0


def test_empty_report_is_honest(store: Store) -> None:
    report = apqp.apqp_report(store, as_of="2027-01-20")
    assert report["overdue_deliverables"] == []
    assert report["programmes"] == []
    assert report["readiness_open"] == 0


def test_bundle_round_trip(store: Store, tmp_path: Path) -> None:
    from meltmark import exporting, transfer

    _programme(store)
    apqp.add_deliverable(store, ACTOR, "D-1", "APQP-1", "planning", "Voice of customer")
    apqp.close_deliverable(store, ACTOR, "D-1", "waived", "customer waived")
    apqp.record_gate(store, ACTOR, "G-1", "APQP-1", "approved", "board")
    apqp.add_milestone(store, ACTOR, "M-1", "APQP-1", "PPAP", "2027-02-01")
    apqp.add_readiness_item(store, ACTOR, "R-1", "APQP-1", "quality", "Control plan live")
    bundle = exporting.export_bundle(store)
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, ACTOR, bundle)
        assert result["errors"] == []
        restored = apqp.get_programme(fresh, "APQP-1")
        assert restored["phase"] == "product_design"
        assert apqp.get_deliverable(fresh, "D-1")["status"] == "waived"
        assert apqp.get_readiness_item(fresh, "R-1")["area"] == "quality"
        audit_rows = fresh.aggregate("SELECT COUNT(*) AS n FROM audit")
        assert int(audit_rows["n"]) > 0
    finally:
        fresh.close()
