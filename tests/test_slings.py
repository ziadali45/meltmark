"""Lifting slings: angle derating, lift approval,
examination quarantine and the report."""

from pathlib import Path

import pytest

from meltmark import slings
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def test_derating_and_lift_plan(foundry: Store) -> None:
    slings.create_sling(foundry, ACTOR, "SLG-1", "chain", 2000, legs=2)
    slings.record_exam(foundry, ACTOR, "EXM-1", "SLG-1", "pass")
    plan = slings.plan_lift(foundry, "SLG-1", 1500, angle_degrees=90)
    assert plan["capacity_kg"] == 1414
    assert plan["approved"] is False
    assert "load exceeds derated capacity" in plan["reasons"]
    plan = slings.plan_lift(foundry, "SLG-1", 1000, angle_degrees=60)
    assert plan["approved"] is True
    with pytest.raises(ValidationError, match="angle"):
        slings.plan_lift(foundry, "SLG-1", 100, angle_degrees=45)


def test_failed_exam_quarantines(foundry: Store) -> None:
    slings.create_sling(foundry, ACTOR, "SLG-1", "webbing", 1000)
    sling = slings.record_exam(foundry, ACTOR, "EXM-1", "SLG-1", "fail")
    assert sling["status"] == "quarantined"
    report = slings.report(foundry)
    assert report["quarantined"] == ["SLG-1"]
    sling = slings.record_exam(foundry, ACTOR, "EXM-2", "SLG-1", "pass")
    assert sling["status"] == "in_service"


def test_sling_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    slings.create_sling(foundry, ACTOR, "SLG-1", "wire_rope", 3000)
    slings.record_exam(foundry, ACTOR, "EXM-1", "SLG-1", "advisory")
    with restored(foundry, tmp_path) as fresh:
        sling = slings.get_sling(fresh, "SLG-1")
        assert sling["last_result"] == "advisory"
