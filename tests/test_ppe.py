"""PPE: stock, issue and return lifecycle, replacement due
and the stock report."""

from pathlib import Path

import pytest

from meltmark import ppe
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def test_issue_and_return_good_kit(foundry: Store) -> None:
    ppe.create_item(foundry, ACTOR, "PPE-1", "apron", 180, size="L", cost_cents=4500)
    item = ppe.issue_item(foundry, ACTOR, "ISS-1", "PPE-1", "EMP-1")
    assert item["status"] == "issued"
    assert item["holder"] == "EMP-1"
    item = ppe.return_item(foundry, ACTOR, "PPE-1", condition="worn")
    assert item["status"] == "in_stock"
    assert item["holder"] is None


def test_damaged_kit_retires(foundry: Store) -> None:
    ppe.create_item(foundry, ACTOR, "PPE-1", "gloves", 90)
    ppe.issue_item(foundry, ACTOR, "ISS-1", "PPE-1", "EMP-1")
    item = ppe.return_item(foundry, ACTOR, "PPE-1", condition="damaged")
    assert item["status"] == "retired"
    with pytest.raises(ValidationError, match="not in stock"):
        ppe.issue_item(foundry, ACTOR, "ISS-2", "PPE-1", "EMP-2")
    with pytest.raises(ValidationError, match="not issued"):
        ppe.return_item(foundry, ACTOR, "PPE-1")


def test_report_stock_gaps(foundry: Store) -> None:
    ppe.create_item(foundry, ACTOR, "PPE-1", "helmet", 365)
    ppe.create_item(foundry, ACTOR, "PPE-2", "helmet", 365)
    ppe.issue_item(foundry, ACTOR, "ISS-1", "PPE-1", "EMP-1")
    report = ppe.report(foundry)
    assert report["items"] == 2
    assert report["by_kind"]["helmet"]["in_stock"] == 1
    assert "gloves" in report["kinds_out_of_stock"]
    assert "helmet" not in report["kinds_out_of_stock"]


def test_ppe_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    ppe.create_item(foundry, ACTOR, "PPE-1", "boots", 270, size="44")
    ppe.issue_item(foundry, ACTOR, "ISS-1", "PPE-1", "EMP-1")
    with restored(foundry, tmp_path) as fresh:
        item = ppe.get_item(fresh, "PPE-1")
        assert item["status"] == "issued"
        assert item["holder"] == "EMP-1"
