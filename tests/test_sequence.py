"""Heat sequencing: changeover cost, optimiser order, release gate
and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import sequence
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _plan(store: Store) -> None:
    sequence.create_plan(store, ACTOR, "SEQ-1", "F1", planned_on="2027-01-01")


def test_evaluation_charges_default_wash(foundry: Store) -> None:
    _plan(foundry)
    sequence.add_step(foundry, ACTOR, "ST-1", "SEQ-1", "H-1", "iron", 800, 90, 600)
    plan = sequence.add_step(foundry, ACTOR, "ST-2", "SEQ-1", "H-2", "aluminium", 400, 60, 560)
    evaluation = plan["evaluation"]
    assert evaluation["changeover_minutes"] == 45
    assert evaluation["flush_kg"] == 120
    assert evaluation["makespan_minutes"] == 195
    assert evaluation["score"] == 315
    assert evaluation["steps"][1]["start_minute"] == 495


def test_stated_rule_replaces_default(foundry: Store) -> None:
    _plan(foundry)
    sequence.add_step(foundry, ACTOR, "ST-1", "SEQ-1", "H-1", "iron", 800, 90, 600)
    sequence.add_step(foundry, ACTOR, "ST-2", "SEQ-1", "H-2", "aluminium", 400, 60, 560)
    sequence.set_changeover_rule(foundry, ACTOR, "CR-1", "iron", "aluminium", 20, 40)
    assert sequence.get_plan(foundry, "SEQ-1")["evaluation"]["score"] == 210
    sequence.set_changeover_rule(foundry, ACTOR, "CR-2", "iron", "aluminium", 10, 5)
    assert sequence.get_plan(foundry, "SEQ-1")["evaluation"]["changeover_minutes"] == 10


def test_optimiser_groups_families(foundry: Store) -> None:
    _plan(foundry)
    sequence.add_step(foundry, ACTOR, "ST-1", "SEQ-1", "H-1", "iron", 800, 90, 1200)
    sequence.add_step(foundry, ACTOR, "ST-2", "SEQ-1", "H-2", "aluminium", 400, 60, 1200)
    sequence.add_step(foundry, ACTOR, "ST-3", "SEQ-1", "H-3", "iron", 800, 90, 1200)
    plan = sequence.optimise_plan(foundry, ACTOR, "SEQ-1")
    families = [step["alloy_family"] for step in plan["steps"]]
    assert families in (["iron", "iron", "aluminium"], ["aluminium", "iron", "iron"])
    assert plan["score_after"] < plan["score_before"]
    assert plan["status"] == "optimised"
    assert sequence.release_plan(foundry, ACTOR, "SEQ-1")["status"] == "released"


def test_release_refuses_late_plan(foundry: Store) -> None:
    _plan(foundry)
    sequence.add_step(foundry, ACTOR, "ST-1", "SEQ-1", "H-1", "iron", 800, 90, 400)
    sequence.add_step(foundry, ACTOR, "ST-2", "SEQ-1", "H-2", "iron", 800, 90, 500)
    sequence.optimise_plan(foundry, ACTOR, "SEQ-1")
    with pytest.raises(ConflictError, match="late steps"):
        sequence.release_plan(foundry, ACTOR, "SEQ-1")


def test_step_guards(foundry: Store) -> None:
    _plan(foundry)
    sequence.add_step(foundry, ACTOR, "ST-1", "SEQ-1", "H-1", "iron", 800, 90, 900)
    with pytest.raises(ConflictError, match="already sequences"):
        sequence.add_step(foundry, ACTOR, "ST-2", "SEQ-1", "H-1", "iron", 800, 90, 900)
    with pytest.raises(ValidationError, match="alloy family"):
        sequence.add_step(foundry, ACTOR, "ST-3", "SEQ-1", "H-3", "unobtanium", 800, 90, 900)
    with pytest.raises(ConflictError, match="at least two steps"):
        sequence.optimise_plan(foundry, ACTOR, "SEQ-1")


def test_greedy_order_beyond_exact_limit(foundry: Store) -> None:
    _plan(foundry)
    families = ["iron", "aluminium"] * 5
    for index, family in enumerate(families, start=1):
        sequence.add_step(
            foundry, ACTOR, f"ST-{index}", "SEQ-1", f"H-{index}", family, 500, 60, 1400
        )
    plan = sequence.optimise_plan(foundry, ACTOR, "SEQ-1")
    assert plan["evaluation"]["changeover_minutes"] == 45
    assert plan["score_after"] < plan["score_before"]


def test_report_by_furnace(foundry: Store) -> None:
    _plan(foundry)
    sequence.add_step(foundry, ACTOR, "ST-1", "SEQ-1", "H-1", "iron", 800, 90, 900)
    report = sequence.sequence_report(foundry)
    assert report["plans"] == 1
    assert report["by_furnace"][0]["furnace_code"] == "F1"
    assert report["by_furnace"][0]["mean_score"] == 90


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _plan(foundry)
    sequence.add_step(foundry, ACTOR, "ST-1", "SEQ-1", "H-1", "iron", 800, 90, 900)
    sequence.set_changeover_rule(foundry, ACTOR, "CR-1", "iron", "aluminium", 20, 40)
    with restored(foundry, tmp_path) as fresh:
        plan = sequence.get_plan(fresh, "SEQ-1")
        assert plan["steps"][0]["heat_code"] == "H-1"
        assert sequence.changeover_cost(sequence._rules(fresh), "iron", "aluminium") == (20, 40)
