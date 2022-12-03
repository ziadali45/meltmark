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
