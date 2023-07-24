"""FMEA: action priority, high-risk action requirement, approval
gating and revised scoring after actions close."""

import pytest

from meltmark import fmea
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_action_priority_rules() -> None:
    assert fmea.action_priority(9, 2, 2) == "high"
    assert fmea.action_priority(7, 4, 2) == "high"
    assert fmea.action_priority(5, 8, 5) == "high"
    assert fmea.action_priority(7, 2, 2) == "medium"
    assert fmea.action_priority(3, 3, 3) == "low"


def test_high_priority_needs_action(foundry: Store) -> None:
    fmea.create_study(foundry, ACTOR, "FMEA-1", "PH-100", "Pump housing PFMEA", owner="sam")
    with pytest.raises(ValidationError, match="high action-priority"):
        fmea.add_item(
            foundry, ACTOR, "FI-1", "FMEA-1", "pouring", "cold shut",
            "leak at pressure test", "low pour temperature", 9, 4, 5,
        )  # fmt: skip
    item = fmea.add_item(
        foundry, ACTOR, "FI-1", "FMEA-1", "pouring", "cold shut",
        "leak at pressure test", "low pour temperature", 9, 4, 5,
        recommended_action="pyrometer interlock", action_owner="lee",
        action_due_on="2027-01-15",
    )  # fmt: skip
    assert item["rpn"] == 180 and item["action_priority"] == "high"
    study = fmea.get_study(foundry, "FMEA-1")
    assert study["items"][0]["code"] == "FI-1"


def test_approval_and_revised_scores(foundry: Store) -> None:
    fmea.create_study(foundry, ACTOR, "FMEA-1", "PH-100", "Pump housing PFMEA", owner="sam")
    fmea.add_item(
        foundry, ACTOR, "FI-1", "FMEA-1", "pouring", "cold shut", "leak",
        "low temperature", 9, 4, 5, recommended_action="interlock",
        action_owner="lee", action_due_on="2026-12-20",
    )  # fmt: skip
    with pytest.raises(ConflictError, match="overdue high-priority"):
        fmea.approve_study(foundry, ACTOR, "FMEA-1", "lee", approved_on="2026-12-25")
    closed = fmea.close_action(foundry, ACTOR, "FI-1", 9, 2, 3)
    assert closed["revised_rpn"] == 54 and closed["action_status"] == "done"
    approved = fmea.approve_study(foundry, ACTOR, "FMEA-1", "lee", approved_on="2026-12-25")
    assert approved["status"] == "approved"
    report = fmea.fmea_report(foundry, "2026-12-25")
    assert report["open_high_priority"] == [] and report["rpn_reduction"] == 126
    assert fmea.list_studies(foundry, status="approved")[0]["code"] == "FMEA-1"


def test_control_plan_coverage(foundry: Store) -> None:
    fmea.create_study(foundry, ACTOR, "FMEA-1", "PH-100", "PFMEA", owner="sam")
    fmea.add_item(
        foundry, ACTOR, "FI-1", "FMEA-1", "pouring", "cold shut", "leak",
        "low temperature", 9, 4, 5, recommended_action="interlock",
        action_owner="lee", action_due_on="2027-01-15",
    )  # fmt: skip
    fmea.approve_study(foundry, ACTOR, "FMEA-1", "lee", approved_on="2026-12-25")
    assert fmea.control_coverage(foundry, "PH-100")["uncovered"] == ["FI-1"]
    fmea.create_control_plan(foundry, ACTOR, "CP-1", "PH-100", "Control plan", owner="sam")
    plan = fmea.add_control_line(
        foundry, ACTOR, "CL-1", "CP-1", "pouring", "pour temperature",
        "1380-1420 C", "measurement", sample_size=1, frequency="every ladle",
        fmea_item_code="FI-1",
    )  # fmt: skip
    assert plan["lines"][0]["fmea_item_code"] == "FI-1"
    fmea.approve_control_plan(foundry, ACTOR, "CP-1", "lee", approved_on="2026-12-25")
    coverage = fmea.control_coverage(foundry, "PH-100")
    assert coverage["covered"] == ["FI-1"] and coverage["uncovered"] == []
    assert fmea.list_control_plans(foundry, status="approved")[0]["code"] == "CP-1"
