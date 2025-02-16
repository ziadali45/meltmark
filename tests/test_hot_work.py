"""Hot-work permits: every check passes before work starts, and
the fire watch stands thirty minutes past the work."""

from pathlib import Path

import pytest

from meltmark import hot_work, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _issued(store: Store, valid_minutes: int = 480) -> None:
    hot_work.issue_permit(
        store,
        ACTOR,
        "HW-1",
        "pattern shop",
        "welding",
        valid_minutes=valid_minutes,
        location="bay 3",
        fire_watch="op-9",
        valid_on="2027-01-01",
    )


def _pass_checks(store: Store) -> None:
    for index, kind in enumerate(specs.HOT_WORK_CHECKS):
        hot_work.record_check(store, ACTOR, f"HC-{index}", "HW-1", kind, "pass", "ruth")


def test_hot_work_start_names_missing_checks(foundry: Store) -> None:
    _issued(foundry)
    hot_work.record_check(foundry, ACTOR, "HC-0", "HW-1", "gas_test", "pass", "ruth")
    with pytest.raises(ConflictError, match="checks missing: combustibles_cleared"):
        hot_work.start_work(foundry, ACTOR, "HW-1", "09:00")


def test_hot_work_failed_check_can_be_fixed(foundry: Store) -> None:
    _issued(foundry)
    _pass_checks(foundry)
    hot_work.record_check(foundry, ACTOR, "HC-X", "HW-1", "gas_test", "fail", "ruth")
    with pytest.raises(ConflictError, match="checks failed: gas_test"):
        hot_work.start_work(foundry, ACTOR, "HW-1", "09:00")
    fixed = hot_work.record_check(foundry, ACTOR, "HC-Y", "HW-1", "gas_test", "pass", "ruth")
    assert fixed["ready_to_start"] is True
    assert len(fixed["checks"]) == len(specs.HOT_WORK_CHECKS)
    assert hot_work.start_work(foundry, ACTOR, "HW-1", "09:00")["status"] == "active"


def test_hot_work_close_needs_thirty_minute_watch(foundry: Store) -> None:
    _issued(foundry)
    _pass_checks(foundry)
    hot_work.start_work(foundry, ACTOR, "HW-1", "09:00")
    with pytest.raises(ConflictError, match="thirty required"):
        hot_work.close_permit(foundry, ACTOR, "HW-1", "11:00", "11:10")
    closed = hot_work.close_permit(foundry, ACTOR, "HW-1", "11:00", "11:30")
    assert closed["status"] == "closed"


def test_hot_work_cannot_outrun_permit(foundry: Store) -> None:
    _issued(foundry, valid_minutes=60)
    _pass_checks(foundry)
    hot_work.start_work(foundry, ACTOR, "HW-1", "09:00")
    with pytest.raises(ConflictError, match="beyond the 60 minute permit"):
        hot_work.close_permit(foundry, ACTOR, "HW-1", "11:00", "11:45")
    with pytest.raises(ValidationError, match="HH:MM"):
        hot_work.close_permit(foundry, ACTOR, "HW-1", "eleven", "11:45")


def test_hot_work_report_lists_stale_permits(foundry: Store) -> None:
    _issued(foundry)
    report = hot_work.hot_work_report(foundry, as_of="2027-01-03")
    assert report["issued"] == 1
    assert [row["code"] for row in report["stale_open"]] == ["HW-1"]
    assert report["by_area"][0]["area"] == "pattern shop"
    assert [p["code"] for p in hot_work.list_permits(foundry, area="pattern shop")] == ["HW-1"]


def test_hot_work_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _issued(foundry)
    _pass_checks(foundry)
    hot_work.start_work(foundry, ACTOR, "HW-1", "09:00")
    hot_work.close_permit(foundry, ACTOR, "HW-1", "11:00", "11:45")
    with restored(foundry, tmp_path) as fresh:
        permit = hot_work.get_permit(fresh, "HW-1")
        assert permit["status"] == "closed"
        assert permit["watch_ended_at"] == "11:45"
        assert permit["ready_to_start"] is True
