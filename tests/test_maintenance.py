import pytest

from meltmark import heats, maintenance
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_plan_needs_a_trigger(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="needs a calendar"):
        maintenance.create_plan(foundry, ACTOR, "PM-1", "furnace", "F1", "Inspect")


def test_calendar_plan_generates_once(foundry: Store) -> None:
    plan = maintenance.create_plan(
        foundry,
        ACTOR,
        "PM-1",
        "furnace",
        "F1",
        "Monthly inspection",
        interval_days=30,
        at="2026-12-01T08:00:00+00:00",
    )
    assert plan["next_due_at"].startswith("2026-12-31")
    early = maintenance.generate_due(foundry, ACTOR, "2026-12-15T08:00:00+00:00")
    assert early["created"] == []
    due = maintenance.generate_due(foundry, ACTOR, "2027-01-02T08:00:00+00:00")
    assert [row["code"] for row in due["created"]] == ["PM-1-WO-1"]
    assert due["created"][0]["due_reasons"] == ["calendar"]
    again = maintenance.generate_due(foundry, ACTOR, "2027-01-03T08:00:00+00:00")
    assert again["created"] == []


def test_heats_and_lining_triggers(foundry: Store) -> None:
    maintenance.create_plan(
        foundry, ACTOR, "PM-HEATS", "furnace", "F1", "Burner check", interval_heats=1
    )
    maintenance.create_plan(
        foundry, ACTOR, "PM-LINING", "furnace", "F1", "Reline soon", lining_threshold=49
    )
    assert maintenance.get_plan(foundry, "PM-HEATS")["due"] is False
    heats.transition(foundry, ACTOR, "H-1", "melted")  # lining 1/50, remaining 49
    assert maintenance.get_plan(foundry, "PM-HEATS")["due_reasons"] == ["heats"]
    assert maintenance.get_plan(foundry, "PM-LINING")["due_reasons"] == ["lining"]
    created = maintenance.generate_due(foundry, ACTOR)["created"]
    kinds = {row["plan_code"]: row["kind"] for row in created}
    assert kinds == {"PM-HEATS": "preventive", "PM-LINING": "reline"}
