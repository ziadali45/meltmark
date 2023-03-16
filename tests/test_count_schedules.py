"""Recurring count schedules: due detection, run, pause."""

import pytest

from meltmark import count_schedules
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def test_schedule_due_and_run_advances(store: Store) -> None:
    seed_foundry(store)
    made = count_schedules.create_schedule(store, ACTOR, "SCH-1", "tooling", 30, "2026-12-01")
    assert made["status"] == "active"
    assert count_schedules.due_schedules(store, "2026-11-30") == []
    due = count_schedules.due_schedules(store, "2026-12-05")
    assert [row["code"] for row in due] == ["SCH-1"]
    ran = count_schedules.run_schedule(store, ACTOR, "SCH-1", "CNT-9", "2026-12-05")
    assert ran["session"]["code"] == "CNT-9"
    assert ran["session"]["kind"] == "tooling"
    assert ran["schedule"]["next_due_on"] == "2027-01-04"
    assert ran["schedule"]["last_session_code"] == "CNT-9"
    assert count_schedules.due_schedules(store, "2026-12-05") == []


def test_schedule_pause_blocks_run_and_due(store: Store) -> None:
    seed_foundry(store)
    count_schedules.create_schedule(store, ACTOR, "SCH-2", "core", 7, "2026-12-01")
    paused = count_schedules.set_schedule_status(store, ACTOR, "SCH-2", "paused")
    assert paused["status"] == "paused"
    assert count_schedules.due_schedules(store, "2026-12-31") == []
    with pytest.raises(ValidationError):
        count_schedules.run_schedule(store, ACTOR, "SCH-2", "CNT-10", "2026-12-02")
    resumed = count_schedules.set_schedule_status(store, ACTOR, "SCH-2", "active")
    assert resumed["status"] == "active"
    assert len(count_schedules.list_schedules(store, status="active")) == 1


def test_schedule_validation(store: Store) -> None:
    seed_foundry(store)
    with pytest.raises(ValidationError):
        count_schedules.create_schedule(store, ACTOR, "SCH-3", "bogus", 7, "2026-12-01")
    with pytest.raises(ValidationError):
        count_schedules.create_schedule(store, ACTOR, "SCH-3", "core", 0, "2026-12-01")
    with pytest.raises(ValidationError):
        count_schedules.list_schedules(store, status="bogus")
