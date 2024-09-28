"""Containment: exit gated on quantity, defect ceiling and zero
escapes; extension and overdue review reporting."""

from pathlib import Path

import pytest

from meltmark import containment
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _plan(store: Store) -> None:
    containment.create_plan(store, ACTOR, "CP-1", "ACME", "PH-100", "new_launch", 1_000,
                            exit_defect_bp=100, started_on="2027-01-01",
                            review_on="2027-02-01")  # fmt: skip


def test_exit_gates(foundry: Store) -> None:
    _plan(foundry)
    containment.record_inspection(foundry, ACTOR, "CI-1", "CP-1", 600, defects_found=3,
                                  inspected_on="2027-01-10")  # fmt: skip
    with pytest.raises(ConflictError, match="of 1000 required"):
        containment.exit_plan(foundry, ACTOR, "CP-1")
    containment.record_inspection(foundry, ACTOR, "CI-2", "CP-1", 500, defects_found=2,
                                  inspected_on="2027-01-20")  # fmt: skip
    plan = containment.get_plan(foundry, "CP-1")
    assert plan["inspected_total"] == 1_100
    assert plan["defect_bp"] == 45
    assert plan["exit_ready"] is True
    exited = containment.exit_plan(foundry, ACTOR, "CP-1", "2027-01-25")
    assert exited["status"] == "exited"
    with pytest.raises(ConflictError, match="has exited"):
        containment.record_inspection(foundry, ACTOR, "CI-3", "CP-1", 10)


def test_escape_blocks_exit(foundry: Store) -> None:
    _plan(foundry)
    containment.record_inspection(foundry, ACTOR, "CI-1", "CP-1", 1_200, escapes=1)
    with pytest.raises(ConflictError, match="escapes"):
        containment.exit_plan(foundry, ACTOR, "CP-1")
    extended = containment.extend_plan(foundry, ACTOR, "CP-1", "escape investigation",
                                       "2027-03-01")  # fmt: skip
    assert extended["status"] == "extended"


def test_report_overdue_review(foundry: Store) -> None:
    _plan(foundry)
    report = containment.containment_report(foundry, as_of="2027-02-15")
    assert report["review_overdue"] == ["CP-1"]
    assert report["exit_ready"] == []


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _plan(foundry)
    containment.record_inspection(foundry, ACTOR, "CI-1", "CP-1", 1_000)
    containment.exit_plan(foundry, ACTOR, "CP-1", "2027-01-25")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        plan = containment.get_plan(fresh, "CP-1")
        assert plan["status"] == "exited"
        assert plan["inspected_total"] == 1_000
    finally:
        fresh.close()


def test_list_plans_batches_inspections(foundry: Store) -> None:
    _plan(foundry)
    containment.create_plan(
        foundry, ACTOR, "CP-2", "ACME", "PH-200", "customer_escape", 500, started_on="2027-01-05"
    )
    containment.record_inspection(foundry, ACTOR, "CI-1", "CP-1", 600, defects_found=3)
    containment.record_inspection(foundry, ACTOR, "CI-2", "CP-1", 500, defects_found=2)
    plans = {plan["code"]: plan for plan in containment.list_plans(foundry)}
    assert plans["CP-1"]["inspected_total"] == 1_100
    assert plans["CP-1"]["defect_bp"] == 45
    assert plans["CP-1"]["exit_ready"] is True
    assert plans["CP-1"]["customer_code"] == "ACME"
    assert plans["CP-2"]["inspections"] == []
    assert plans["CP-2"]["inspected_total"] == 0
    assert plans["CP-2"]["exit_ready"] is False
