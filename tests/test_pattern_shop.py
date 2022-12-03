import pytest

from meltmark import pattern_shop, tooling
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store


def _pattern(store: Store) -> None:
    tooling.create_tooling(store, "sam", "PAT-1", "pattern", "Housing pattern", cavities=4)
    tooling.create_tooling(store, "sam", "CB-1", "core_box", "Housing core box", cavities=2)


def test_profile_storage_and_replacement(store: Store) -> None:
    _pattern(store)
    profiled = pattern_shop.set_profile(
        store,
        "sam",
        "PAT-1",
        storage_location="Rack A3",
        purchase_cost_cents=250_000,
        expected_castings=5_000,
        acquired_on="2026-01-15",
    )
    assert profiled["storage_location"] == "Rack A3"
    assert profiled["profile"]["purchase_cost_cents"] == 250_000
    assert profiled["profile"]["expected_castings"] == 5_000
    moved = pattern_shop.set_profile(store, "sam", "PAT-1", storage_location="Rack B1")
    assert moved["storage_location"] == "Rack B1"
    assert moved["profile"]["purchase_cost_cents"] == 0
    assert pattern_shop.tool_profile(store, "CB-1")["profile"] is None
    by_location = pattern_shop.list_by_location(store)
    assert [(row["code"], row["storage_location"]) for row in by_location] == [
        ("CB-1", ""),
        ("PAT-1", "Rack B1"),
    ]
    assert [row["code"] for row in pattern_shop.list_by_location(store, "Rack B1")] == ["PAT-1"]
    with pytest.raises(ValidationError, match="expected castings"):
        pattern_shop.set_profile(store, "sam", "PAT-1", expected_castings=0)
    with pytest.raises(ValidationError, match="purchase cost"):
        pattern_shop.set_profile(store, "sam", "PAT-1", purchase_cost_cents=-1)


def test_failed_inspection_moves_tool_to_maintenance(store: Store) -> None:
    _pattern(store)
    passed = pattern_shop.record_inspection(
        store,
        "sam",
        "TI-1",
        "PAT-1",
        "visual",
        "pass",
        "2026-12-01",
        next_due_on="2027-03-01",
        inspector="lee",
    )
    assert passed["tooling_status"] == "available"
    failed = pattern_shop.record_inspection(
        store, "sam", "TI-2", "PAT-1", "dimensional", "fail", "2026-12-10", notes="worn gate"
    )
    assert failed["tooling_status"] == "maintenance"
    assert tooling.get_tooling(store, "PAT-1")["status"] == "maintenance"
    assert [row["code"] for row in pattern_shop.list_inspections(store, "PAT-1")] == [
        "TI-1",
        "TI-2",
    ]
    assert [row["code"] for row in pattern_shop.list_inspections(store, result="fail")] == ["TI-2"]
    with pytest.raises(ValidationError, match="must be after"):
        pattern_shop.record_inspection(
            store,
            "sam",
            "TI-3",
            "PAT-1",
            "visual",
            "pass",
            "2026-12-11",
            next_due_on="2026-12-11",
        )


def test_inspections_due_lists_uninspected_and_overdue(store: Store) -> None:
    _pattern(store)
    pattern_shop.record_inspection(
        store,
        "sam",
        "TI-1",
        "PAT-1",
        "storage_audit",
        "conditional",
        "2026-11-01",
        next_due_on="2026-12-15",
    )
    due = pattern_shop.inspections_due(store, as_of="2026-12-20")
    assert [(row["tooling_code"], row["last_result"]) for row in due] == [
        ("PAT-1", "conditional"),
        ("CB-1", None),
    ]
    not_yet = pattern_shop.inspections_due(store, as_of="2026-12-01")
    assert [row["tooling_code"] for row in not_yet] == ["CB-1"]
    tooling.set_status(store, "sam", "CB-1", "retired")
    assert pattern_shop.inspections_due(store, as_of="2026-12-01") == []
    with pytest.raises(ConflictError, match="retired"):
        pattern_shop.record_inspection(store, "sam", "TI-9", "CB-1", "visual", "pass", "2026-12-02")


def test_repair_blocks_tool_until_finished(store: Store) -> None:
    _pattern(store)
    opened = pattern_shop.open_repair(
        store,
        "sam",
        "TR-1",
        "PAT-1",
        "rebuild worn gate",
        "2026-12-05",
        cost_cents=40_000,
        vendor="Pattern Works",
    )
    assert opened["status"] == "open"
    assert opened["tooling_status"] == "maintenance"
    with pytest.raises(ConflictError, match="already has open repair TR-1"):
        pattern_shop.open_repair(store, "sam", "TR-2", "PAT-1", "second job", "2026-12-06")
    with pytest.raises(ValidationError, match="before it started"):
        pattern_shop.finish_repair(store, "sam", "TR-1", "2026-12-04")
    finished = pattern_shop.finish_repair(
        store, "sam", "TR-1", "2026-12-12", final_cost_cents=45_500
    )
    assert finished["status"] == "completed"
    assert finished["cost_cents"] == 45_500
    assert finished["tooling_status"] == "available"
    with pytest.raises(ConflictError, match="is completed; final"):
        pattern_shop.finish_repair(store, "sam", "TR-1", "2026-12-13")
    totals = pattern_shop.repair_cost_total(store, "PAT-1")
    assert totals == {
        "tooling_code": "PAT-1",
        "completed_repairs": 1,
        "repair_cost_cents": 45_500,
    }


def test_cancelled_repair_keeps_tool_in_maintenance(store: Store) -> None:
    _pattern(store)
    pattern_shop.open_repair(store, "sam", "TR-1", "CB-1", "reline core vent", "2026-12-05")
    cancelled = pattern_shop.cancel_repair(store, "sam", "TR-1", "vendor cannot take it")
    assert cancelled["status"] == "cancelled"
    assert cancelled["tooling_status"] == "maintenance"
    assert [row["code"] for row in pattern_shop.list_repairs(store, status="cancelled")] == ["TR-1"]
    assert pattern_shop.repair_cost_total(store, "CB-1")["repair_cost_cents"] == 0
    held = pattern_shop.open_repair(store, "sam", "TR-2", "CB-1", "in-house fix", "2026-12-07")
    assert held["tooling_status"] == "maintenance"
    done = pattern_shop.finish_repair(store, "sam", "TR-2", "2026-12-09", return_to_service=False)
    assert done["tooling_status"] == "maintenance"
