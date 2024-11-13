"""Lifting register: pass sets the next due date, fail quarantines,
overdue derives against an explicit as-of date."""

from pathlib import Path

import pytest

from meltmark import lifting
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _sling(store: Store, code: str = "SL-1") -> None:
    lifting.create_equipment(
        store, ACTOR, code, "sling", 2_000, description="2-leg chain",
        interval_days=180, next_due_on="2027-01-01",
    )  # fmt: skip


def test_pass_sets_due_date_and_fail_quarantines(foundry: Store) -> None:
    _sling(foundry)
    item = lifting.record_inspection(foundry, ACTOR, "LI-1", "SL-1", "insp-1", "pass", "2027-01-01")
    assert item["next_due_on"] == "2027-06-30"
    assert item["status"] == "in_service"
    with pytest.raises(ValidationError, match="defects stated"):
        lifting.record_inspection(foundry, ACTOR, "LI-2", "SL-1", "insp-1", "fail")
    item = lifting.record_inspection(
        foundry, ACTOR, "LI-2", "SL-1", "insp-1", "fail", "2027-02-01", "cut strands"
    )
    assert item["status"] == "quarantined"
    assert item["last_result"] == "fail"
    item = lifting.record_inspection(foundry, ACTOR, "LI-3", "SL-1", "insp-1", "pass", "2027-02-10")
    assert item["status"] == "in_service"


def test_overdue_derives_against_as_of(foundry: Store) -> None:
    _sling(foundry)
    assert lifting.get_equipment(foundry, "SL-1", as_of="2026-12-31")["overdue"] is False
    overdue = lifting.list_equipment(foundry, as_of="2027-02-01", overdue_only=True)
    assert [row["code"] for row in overdue] == ["SL-1"]
    assert overdue[0]["days_overdue"] == 31
    with pytest.raises(ValidationError, match="needs an as-of date"):
        lifting.list_equipment(foundry, overdue_only=True)


def test_retire_closes_inspections(foundry: Store) -> None:
    _sling(foundry)
    retired = lifting.retire_equipment(foundry, ACTOR, "SL-1", "stretched links")
    assert retired["status"] == "retired"
    with pytest.raises(ConflictError, match="inspections closed"):
        lifting.record_inspection(foundry, ACTOR, "LI-1", "SL-1", "insp-1", "pass")
    with pytest.raises(ConflictError, match="already retired"):
        lifting.retire_equipment(foundry, ACTOR, "SL-1", "again")


def test_report_names_overdue_and_quarantined(foundry: Store) -> None:
    _sling(foundry)
    _sling(foundry, "SL-2")
    lifting.record_inspection(
        foundry, ACTOR, "LI-1", "SL-2", "insp-1", "fail", "2027-01-05", "bent hook"
    )
    report = lifting.lifting_report(foundry, "2027-02-01")
    assert report["quarantined"] == 1
    assert report["overdue"] == [{"code": "SL-1", "next_due_on": "2027-01-01", "days_overdue": 31}]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _sling(foundry)
    lifting.record_inspection(foundry, ACTOR, "LI-1", "SL-1", "insp-1", "pass", "2027-01-01")
    with restored(foundry, tmp_path) as fresh:
        item = lifting.get_equipment(fresh, "SL-1")
        assert item["next_due_on"] == "2027-06-30"
        assert item["inspection_count"] == 1
        assert item["inspections"][0]["inspector"] == "insp-1"
