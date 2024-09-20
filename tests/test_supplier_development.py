"""Supplier development: plan activation needs an objective, project
completion needs a result, phase-out completion is gated on dates
and cover, and the report surfaces stale negatives."""

from pathlib import Path

import pytest

from meltmark import supplier_development as dev
from meltmark import suppliers
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


@pytest.fixture()
def two_suppliers(store: Store) -> Store:
    suppliers.create_supplier(store, ACTOR, "PIG-1", "Pig Iron Co")
    suppliers.create_supplier(store, ACTOR, "PIG-2", "Better Pig Co")
    return store


def test_plan_activation_needs_objective(two_suppliers: Store) -> None:
    dev.create_plan(two_suppliers, ACTOR, "DP-1", "PIG-1", "Improve chemistry control")
    with pytest.raises(ConflictError, match="objective"):
        dev.set_plan_status(two_suppliers, ACTOR, "DP-1", "active")
    dev.create_plan(two_suppliers, ACTOR, "DP-2", "PIG-1", "Second plan",
                    objective="Cpk above 1.33 on carbon")  # fmt: skip
    active = dev.set_plan_status(two_suppliers, ACTOR, "DP-2", "active")
    assert active["started_on"] is not None


def test_plan_completion_needs_projects_done(two_suppliers: Store) -> None:
    dev.create_plan(two_suppliers, ACTOR, "DP-1", "PIG-1", "Plan", objective="Fewer inclusions")
    dev.set_plan_status(two_suppliers, ACTOR, "DP-1", "active")
    dev.add_project(two_suppliers, ACTOR, "IP-1", "PIG-1", "Filtration trial",
                    plan_code="DP-1", baseline="42 ppm", target="below 15 ppm")  # fmt: skip
    with pytest.raises(ConflictError, match="unfinished"):
        dev.set_plan_status(two_suppliers, ACTOR, "DP-1", "completed")
    with pytest.raises(ConflictError, match="result"):
        dev.set_project_status(two_suppliers, ACTOR, "IP-1", "completed")
    done = dev.set_project_status(two_suppliers, ACTOR, "IP-1", "completed",
                                  result="11 ppm over three heats")  # fmt: skip
    assert done["completed_on"] is not None
    assert dev.set_plan_status(two_suppliers, ACTOR, "DP-1", "completed")["status"] == "completed"


def test_visit_rules_and_report(two_suppliers: Store) -> None:
    dev.record_visit(two_suppliers, ACTOR, "V-1", "PIG-1", "2027-01-10", "sam",
                     "assessment", "negative", findings="no SPC on carbon",
                     next_visit_on="2027-02-10")  # fmt: skip
    with pytest.raises(ConflictError):
        dev.record_visit(two_suppliers, ACTOR, "V-2", "PIG-1", "2027-02-01", "sam",
                         "follow_up", "mixed", next_visit_on="2027-01-15")  # fmt: skip
    report = dev.development_report(two_suppliers, as_of="2027-03-01")
    assert report["latest_visit_negative"][0]["supplier_code"] == "PIG-1"
    assert report["visits_overdue"][0]["code"] == "V-1"
    dev.record_visit(two_suppliers, ACTOR, "V-3", "PIG-1", "2027-03-05", "sam",
                     "follow_up", "positive", findings="SPC live")  # fmt: skip
    report = dev.development_report(two_suppliers, as_of="2027-03-10")
    assert report["latest_visit_negative"] == []
    assert report["visits_overdue"] == []


def test_phase_out_gates(two_suppliers: Store) -> None:
    dev.start_phase_out(two_suppliers, ACTOR, "PO-1", "PIG-1", "quality",
                        notice_on="2027-01-01", last_order_on="2027-03-01")  # fmt: skip
    with pytest.raises(ConflictError, match="last order"):
        dev.set_phase_out_status(two_suppliers, ACTOR, "PO-1", "completed", as_of="2027-02-01")
    with pytest.raises(ConflictError, match="replacement"):
        dev.set_phase_out_status(two_suppliers, ACTOR, "PO-1", "completed", as_of="2027-03-02")
    dev.start_phase_out(two_suppliers, ACTOR, "PO-2", "PIG-1", "consolidation",
                        last_order_on="2027-02-01", replacement_supplier_code="PIG-2")  # fmt: skip
    done = dev.set_phase_out_status(two_suppliers, ACTOR, "PO-2", "completed", as_of="2027-02-02")
    assert done["status"] == "completed"
    with pytest.raises(ConflictError, match="own replacement"):
        dev.start_phase_out(two_suppliers, ACTOR, "PO-3", "PIG-1", "cost",
                            replacement_supplier_code="PIG-1")  # fmt: skip


def test_bundle_round_trip(two_suppliers: Store, tmp_path: Path) -> None:
    dev.create_plan(two_suppliers, ACTOR, "DP-1", "PIG-1", "Plan", objective="Fewer inclusions")
    dev.add_project(two_suppliers, ACTOR, "IP-1", "PIG-1", "Filtration", plan_code="DP-1")
    dev.record_visit(two_suppliers, ACTOR, "V-1", "PIG-1", "2027-01-10", "sam",
                     "assessment", "mixed")  # fmt: skip
    dev.start_phase_out(two_suppliers, ACTOR, "PO-1", "PIG-1", "quality",
                        replacement_supplier_code="PIG-2", stock_cover_days=45)  # fmt: skip
    fresh = bundle_round_trip(two_suppliers, tmp_path)
    try:
        assert dev.get_plan(fresh, "DP-1")["projects_total"] == 1
        assert dev.get_phase_out(fresh, "PO-1")["stock_cover_days"] == 45
    finally:
        fresh.close()


def test_list_plans_counts_projects_in_one_pass(two_suppliers: Store) -> None:
    dev.create_plan(two_suppliers, ACTOR, "DP-1", "PIG-1", "Plan", objective="Fewer inclusions")
    dev.create_plan(two_suppliers, ACTOR, "DP-2", "PIG-2", "Empty plan", objective="Grow share")
    dev.add_project(two_suppliers, ACTOR, "IP-1", "PIG-1", "Filtration", plan_code="DP-1")
    dev.add_project(two_suppliers, ACTOR, "IP-2", "PIG-1", "Degassing", plan_code="DP-1")
    dev.set_project_status(two_suppliers, ACTOR, "IP-1", "completed", result="12 ppm")
    plans = {plan["code"]: plan for plan in dev.list_plans(two_suppliers)}
    assert plans["DP-1"]["projects_total"] == 2
    assert plans["DP-1"]["projects_completed"] == 1
    assert plans["DP-1"]["supplier_code"] == "PIG-1"
    assert plans["DP-2"]["projects_total"] == 0
    assert plans["DP-2"]["projects_completed"] == 0
    only_pig2 = dev.list_plans(two_suppliers, supplier_code="PIG-2")
    assert [plan["code"] for plan in only_pig2] == ["DP-2"]
