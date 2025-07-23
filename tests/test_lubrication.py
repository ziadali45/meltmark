"""Lubrication points: interval due dates, dose defaulting,
abnormal findings and consumption, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import lubrication
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _point(store: Store) -> None:
    lubrication.create_point(
        store, ACTOR, "LP-1", "Mixer bearing", "EP2", "grease", 30,
        asset_code="MIX-1", dose_ml=50,
    )  # fmt: skip


def test_visit_defaults_to_dose_and_sets_due(foundry: Store) -> None:
    _point(foundry)
    point = lubrication.complete_point(foundry, ACTOR, "LC-1", "LP-1", done_on="2026-11-01")
    assert point["total_ml"] == 50
    assert point["next_due_on"] == "2026-12-01"
    assert point["latest_condition"] == "ok"


def test_explicit_quantity_overrides_dose(foundry: Store) -> None:
    _point(foundry)
    point = lubrication.complete_point(
        foundry, ACTOR, "LC-1", "LP-1", quantity_ml=120, done_on="2026-11-01"
    )
    assert point["total_ml"] == 120


def test_retired_point_refuses_visits(foundry: Store) -> None:
    _point(foundry)
    lubrication.set_point_status(foundry, ACTOR, "LP-1", "retired")
    with pytest.raises(ConflictError, match="visits closed"):
        lubrication.complete_point(foundry, ACTOR, "LC-1", "LP-1")


def test_report_overdue_abnormal_and_consumption(foundry: Store) -> None:
    _point(foundry)
    lubrication.create_point(
        foundry, ACTOR, "LP-2", "Gearbox", "ISO VG 220", "oil", 90, asset_code="GBX-1"
    )
    lubrication.complete_point(
        foundry, ACTOR, "LC-1", "LP-1", condition="contaminated", done_on="2026-11-01"
    )
    report = lubrication.lubrication_report(foundry, "2026-12-20")
    assert report["active_points"] == 2
    assert report["overdue"][0]["days_overdue"] == 19
    assert report["never_visited"] == ["LP-2"]
    assert report["abnormal_findings"][0]["condition"] == "contaminated"
    assert report["consumption_ml_by_lubricant"] == [
        {"lubricant": "EP2", "total_ml": 50},
        {"lubricant": "ISO VG 220", "total_ml": 0},
    ]


def test_lubrication_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _point(foundry)
    lubrication.complete_point(
        foundry, ACTOR, "LC-1", "LP-1", condition="low", done_on="2026-12-01"
    )
    with restored(foundry, tmp_path) as fresh:
        point = lubrication.get_point(fresh, "LP-1")
        assert point["latest_condition"] == "low"
        assert point["next_due_on"] == "2026-12-31"
        assert point["total_ml"] == 50
