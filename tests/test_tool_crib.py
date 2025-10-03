"""Tool crib: issue only when available, return conditions move
status, overdue and lost reporting, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import tool_crib
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _item(store: Store) -> None:
    tool_crib.create_item(store, ACTOR, "TC-1", "Torque wrench", replacement_cents=45000)


def test_issue_and_overdue(foundry: Store) -> None:
    _item(foundry)
    item = tool_crib.issue_item(foundry, ACTOR, "IS-1", "TC-1", "EMP-101", due_on="2026-12-20")
    assert item["status"] == "issued"
    with pytest.raises(ConflictError, match="cannot issue"):
        tool_crib.issue_item(foundry, ACTOR, "IS-2", "TC-1", "EMP-102")
    report = tool_crib.report(foundry, "2026-12-26")
    assert report["overdue"][0]["issued_to"] == "EMP-101"


def test_damaged_return_goes_to_repair(foundry: Store) -> None:
    _item(foundry)
    tool_crib.issue_item(foundry, ACTOR, "IS-1", "TC-1", "EMP-101")
    item = tool_crib.return_item(foundry, ACTOR, "IS-1", condition="damaged")
    assert item["status"] == "repair"
    assert tool_crib.report(foundry)["in_repair"] == ["TC-1"]
    with pytest.raises(ConflictError, match="already returned"):
        tool_crib.return_item(foundry, ACTOR, "IS-1")


def test_lost_return_retires_with_cost(foundry: Store) -> None:
    _item(foundry)
    tool_crib.issue_item(foundry, ACTOR, "IS-1", "TC-1", "EMP-101")
    item = tool_crib.return_item(foundry, ACTOR, "IS-1", condition="lost")
    assert item["status"] == "retired"
    report = tool_crib.report(foundry)
    assert report["lost_replacement_cents"] == 45000


def test_good_return_available_again(foundry: Store) -> None:
    _item(foundry)
    tool_crib.issue_item(foundry, ACTOR, "IS-1", "TC-1", "EMP-101")
    item = tool_crib.return_item(foundry, ACTOR, "IS-1", condition="worn")
    assert item["status"] == "available"
    assert item["last_condition"] == "worn"


def test_tool_crib_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _item(foundry)
    tool_crib.issue_item(foundry, ACTOR, "IS-1", "TC-1", "EMP-101", due_on="2026-12-20")
    with restored(foundry, tmp_path) as fresh:
        item = tool_crib.get_item(fresh, "TC-1")
        assert item["status"] == "issued"
        assert len(tool_crib.report(fresh, "2026-12-26")["overdue"]) == 1
