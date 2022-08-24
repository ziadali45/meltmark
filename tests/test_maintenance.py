import pytest

from meltmark import furnaces, heats, maintenance
from meltmark.errors import ConflictError, ValidationError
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


def test_breakdown_takes_furnace_out_of_service(foundry: Store) -> None:
    order = maintenance.create_work_order(
        foundry,
        ACTOR,
        "WO-1",
        "furnace",
        "F1",
        "breakdown",
        "Burner fault",
        due_at="2026-12-26T08:00:00+00:00",
    )
    assert order["allowed_transitions"] == ["in_progress", "cancelled"]
    assert furnaces.get_furnace(foundry, "F1")["status"] == "maintenance"
    with pytest.raises(ConflictError, match="not available"):
        heats.create_heat(foundry, ACTOR, "H-2", "F1", "GJL250")
    report = maintenance.overdue_report(foundry, "2026-12-27T08:00:00+00:00")
    assert [row["code"] for row in report["overdue"]] == ["WO-1"]
    assert [row["code"] for row in maintenance.list_work_orders(foundry, "open")] == ["WO-1"]


def test_reline_resets_lining_and_records_downtime(foundry: Store) -> None:
    heats.transition(foundry, ACTOR, "H-1", "melted")
    assert furnaces.get_furnace(foundry, "F1")["lining_heats"] == 1
    maintenance.create_work_order(foundry, ACTOR, "WO-R", "furnace", "F1", "reline", "Reline")
    # Planned reline does not block the furnace until it starts.
    assert furnaces.get_furnace(foundry, "F1")["status"] == "available"
    maintenance.start_work_order(foundry, ACTOR, "WO-R", at="2026-12-26T08:00:00+00:00")
    assert furnaces.get_furnace(foundry, "F1")["status"] == "relining"
    done = maintenance.complete_work_order(foundry, ACTOR, "WO-R", at="2026-12-26T20:30:00+00:00")
    assert done["downtime_minutes"] == 750
    furnace = furnaces.get_furnace(foundry, "F1")
    assert (furnace["status"], furnace["lining_heats"]) == ("available", 0)
    records = maintenance.list_relinings(foundry, "F1")
    assert records[0]["previous_heats"] == 1
    assert records[0]["work_order_code"] == "WO-R"
    report = maintenance.overdue_report(foundry)
    assert report["downtime_by_asset"][0]["downtime_minutes"] == 750


def test_plan_completion_advances_and_cancel_releases(foundry: Store) -> None:
    maintenance.create_plan(
        foundry,
        ACTOR,
        "PM-1",
        "furnace",
        "F1",
        "Inspect",
        interval_days=30,
        at="2026-12-01T08:00:00+00:00",
    )
    maintenance.generate_due(foundry, ACTOR, "2027-01-02T08:00:00+00:00")
    maintenance.start_work_order(foundry, ACTOR, "PM-1-WO-1", at="2027-01-02T09:00:00+00:00")
    assert furnaces.get_furnace(foundry, "F1")["status"] == "maintenance"
    done = maintenance.complete_work_order(
        foundry, ACTOR, "PM-1-WO-1", downtime_minutes=45, at="2027-01-02T10:00:00+00:00"
    )
    assert done["downtime_minutes"] == 45
    plan = maintenance.get_plan(foundry, "PM-1", as_of="2027-01-03T08:00:00+00:00")
    assert plan["due"] is False
    assert plan["next_due_at"].startswith("2027-02-01")
    assert furnaces.get_furnace(foundry, "F1")["status"] == "available"
    maintenance.create_work_order(foundry, ACTOR, "WO-B", "furnace", "F1", "breakdown", "Fault")
    assert furnaces.get_furnace(foundry, "F1")["status"] == "maintenance"
    maintenance.cancel_work_order(foundry, ACTOR, "WO-B")
    assert furnaces.get_furnace(foundry, "F1")["status"] == "available"
    assert maintenance.retire_plan(foundry, ACTOR, "PM-1")["status"] == "retired"
