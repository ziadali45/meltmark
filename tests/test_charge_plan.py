"""Charge optimisation: solver blends, availability limits,
release gates and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import charge_plan
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _plan(store: Store) -> None:
    charge_plan.create_plan(store, ACTOR, "CH-1", "GJL250", "C", 1000, 320, 360)
    charge_plan.add_candidate(store, ACTOR, "CC-1", "CH-1", "pig iron", 55, 420, 2000, 900)
    charge_plan.add_candidate(store, ACTOR, "CC-2", "CH-1", "steel scrap", 30, 20, 2000, 300)
    charge_plan.add_candidate(store, ACTOR, "CC-3", "CH-1", "returns", 40, 340, 400, 200)


def test_solver_uses_availability_limited_returns(foundry: Store) -> None:
    _plan(foundry)
    plan = charge_plan.optimise_plan(foundry, ACTOR, "CH-1")
    amounts = {line["candidate_code"]: line["kg"] for line in plan["blend"]}
    assert amounts == {"CC-1": 430, "CC-2": 170, "CC-3": 400}
    summary = plan["blend_summary"]
    assert summary["total_kg"] == 1000
    assert summary["element_bp"] == 320
    assert summary["cost_cents"] == 44750
    assert summary["carbon_milli_kg"] == 518000
    assert plan["status"] == "optimised"


def test_pair_blend_when_returns_absent(foundry: Store) -> None:
    charge_plan.create_plan(foundry, ACTOR, "CH-2", "GJL250", "C", 1000, 320, 360)
    charge_plan.add_candidate(foundry, ACTOR, "CC-1", "CH-2", "pig iron", 55, 420, 2000)
    charge_plan.add_candidate(foundry, ACTOR, "CC-2", "CH-2", "steel scrap", 30, 20, 2000)
    plan = charge_plan.optimise_plan(foundry, ACTOR, "CH-2")
    amounts = {line["candidate_code"]: line["kg"] for line in plan["blend"]}
    assert amounts == {"CC-1": 750, "CC-2": 250}
    assert plan["blend_summary"]["cost_cents"] == 48750


def test_single_candidate_inside_window(foundry: Store) -> None:
    charge_plan.create_plan(foundry, ACTOR, "CH-3", "GJL250", "C", 500, 320, 360)
    charge_plan.add_candidate(foundry, ACTOR, "CC-1", "CH-3", "returns", 40, 340, 900)
    plan = charge_plan.optimise_plan(foundry, ACTOR, "CH-3")
    assert plan["blend_summary"]["total_kg"] == 500
    assert plan["blend_summary"]["element_bp"] == 340


def test_infeasible_window_refused(foundry: Store) -> None:
    charge_plan.create_plan(foundry, ACTOR, "CH-4", "GJL250", "C", 1000, 500, 600)
    charge_plan.add_candidate(foundry, ACTOR, "CC-1", "CH-4", "pig iron", 55, 420, 2000)
    charge_plan.add_candidate(foundry, ACTOR, "CC-2", "CH-4", "steel scrap", 30, 20, 2000)
    with pytest.raises(ConflictError, match="no blend"):
        charge_plan.optimise_plan(foundry, ACTOR, "CH-4")


def test_availability_shortage_refused(foundry: Store) -> None:
    charge_plan.create_plan(foundry, ACTOR, "CH-5", "GJL250", "C", 1000, 320, 360)
    charge_plan.add_candidate(foundry, ACTOR, "CC-1", "CH-5", "returns", 40, 340, 400)
    with pytest.raises(ConflictError, match="no blend"):
        charge_plan.optimise_plan(foundry, ACTOR, "CH-5")


def test_release_and_cancel_gates(foundry: Store) -> None:
    _plan(foundry)
    with pytest.raises(ConflictError, match="optimise first"):
        charge_plan.release_plan(foundry, ACTOR, "CH-1")
    charge_plan.optimise_plan(foundry, ACTOR, "CH-1")
    with pytest.raises(ConflictError, match="candidates closed"):
        charge_plan.add_candidate(foundry, ACTOR, "CC-9", "CH-1", "coke", 90, 9000, 100)
    released = charge_plan.release_plan(foundry, ACTOR, "CH-1")
    assert released["status"] == "released"
    with pytest.raises(ConflictError, match="cannot be cancelled"):
        charge_plan.cancel_plan(foundry, ACTOR, "CH-1")


def test_validation_and_duplicate_material(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="window"):
        charge_plan.create_plan(foundry, ACTOR, "CH-6", "GJL250", "C", 1000, 400, 300)
    _plan(foundry)
    with pytest.raises(ConflictError, match="already offers"):
        charge_plan.add_candidate(foundry, ACTOR, "CC-9", "CH-1", "pig iron", 50, 420, 100)


def test_plan_and_candidate_guards(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="positive kilograms"):
        charge_plan.create_plan(foundry, ACTOR, "CH-7", "GJL250", "C", 0, 320, 360)
    charge_plan.create_plan(foundry, ACTOR, "CH-7", "GJL250", "C", 1000, 320, 360)
    with pytest.raises(ConflictError, match="no candidates"):
        charge_plan.optimise_plan(foundry, ACTOR, "CH-7")
    with pytest.raises(ValidationError, match="availability positive"):
        charge_plan.add_candidate(foundry, ACTOR, "CC-1", "CH-7", "pig iron", 55, 420, 0)
    with pytest.raises(ValidationError, match="element content"):
        charge_plan.add_candidate(foundry, ACTOR, "CC-1", "CH-7", "pig iron", 55, 10_001, 100)
    cancelled = charge_plan.cancel_plan(foundry, ACTOR, "CH-7")
    assert cancelled["status"] == "cancelled"
    with pytest.raises(ConflictError, match="already cancelled"):
        charge_plan.cancel_plan(foundry, ACTOR, "CH-7")
    with pytest.raises(ConflictError, match="cannot optimise"):
        charge_plan.optimise_plan(foundry, ACTOR, "CH-7")


def test_report_and_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _plan(foundry)
    charge_plan.optimise_plan(foundry, ACTOR, "CH-1")
    charge_plan.release_plan(foundry, ACTOR, "CH-1")
    report = charge_plan.charge_report(foundry)
    assert report[0]["alloy_code"] == "GJL250"
    assert report[0]["released_kg"] == 1000
    assert report[0]["cost_cents_per_kg"] == 44
    with restored(foundry, tmp_path) as fresh:
        plan = charge_plan.get_plan(fresh, "CH-1")
        assert plan["status"] == "released"
        assert plan["blend_summary"]["cost_cents"] == 44750
        assert len(plan["candidates"]) == 3
