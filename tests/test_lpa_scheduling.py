"""LPA scheduling: due dates advance on completion, grace window,
escalation and the question bank."""

from pathlib import Path

import pytest

from meltmark import exporting, lpa_scheduling, transfer
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def test_completion_advances_schedule(foundry: Store) -> None:
    lpa_scheduling.set_schedule(foundry, ACTOR, "SCH-1", "supervisor", "melting", 7,
                                "2027-01-08", "shift lead")  # fmt: skip
    done = lpa_scheduling.complete_schedule(foundry, ACTOR, "CMP-1", "SCH-1",
                                            "2027-01-07")  # fmt: skip
    assert done["last_completed_on"] == "2027-01-07"
    assert done["next_due_on"] == "2027-01-14"
    assert done["completions"][0]["on_time"] == 1


def test_late_completion_and_escalation(foundry: Store) -> None:
    lpa_scheduling.set_schedule(foundry, ACTOR, "SCH-1", "manager", "molding", 30,
                                "2027-01-01")  # fmt: skip
    due = lpa_scheduling.due_schedules(foundry, as_of="2027-01-10")
    assert due[0]["days_overdue"] == 9
    assert due[0]["escalated"] is True
    done = lpa_scheduling.complete_schedule(foundry, ACTOR, "CMP-1", "SCH-1",
                                            "2027-01-10")  # fmt: skip
    assert done["completions"][0]["on_time"] == 0
    report = lpa_scheduling.schedule_report(foundry, as_of="2027-01-10")
    assert report["on_time_bp"] == 0
    assert report["escalated"] == []


def test_question_bank_and_deactivate(foundry: Store) -> None:
    lpa_scheduling.add_question(foundry, ACTOR, "Q-1", "operator",
                                "Is the charge recipe posted?", "melting")  # fmt: skip
    lpa_scheduling.add_question(foundry, ACTOR, "Q-2", "operator",
                                "Are PPE checks signed?")  # fmt: skip
    questions = lpa_scheduling.list_questions(foundry, "operator", "melting")
    assert [q["code"] for q in questions] == ["Q-1"]
    lpa_scheduling.set_schedule(foundry, ACTOR, "SCH-1", "operator", "melting", 1,
                                "2027-01-02")  # fmt: skip
    lpa_scheduling.deactivate_schedule(foundry, ACTOR, "SCH-1")
    with pytest.raises(ConflictError, match="inactive"):
        lpa_scheduling.complete_schedule(foundry, ACTOR, "CMP-1", "SCH-1", "2027-01-02")
    assert lpa_scheduling.due_schedules(foundry, as_of="2027-01-05") == []


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    lpa_scheduling.set_schedule(foundry, ACTOR, "SCH-1", "executive", "finishing", 90,
                                "2027-04-01")  # fmt: skip
    lpa_scheduling.add_question(foundry, ACTOR, "Q-1", "executive",
                                "Is the quality board current?", "finishing")  # fmt: skip
    bundle = exporting.export_bundle(foundry)
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, ACTOR, bundle)
        assert result["errors"] == []
        schedule = lpa_scheduling.get_schedule(fresh, "SCH-1")
        assert schedule["next_due_on"] == "2027-04-01"
        assert len(lpa_scheduling.list_questions(fresh)) == 1
    finally:
        fresh.close()
