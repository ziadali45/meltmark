"""Cooling water: derived cycles and verdicts, overdue tests,
treatment spend, retired-system guards and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import cooling
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _tower(store: Store) -> None:
    cooling.create_system(store, ACTOR, "CT-1", "Tower 1", "tower", 50_000, serves="furnace coils")


def test_within_limits_verdict(foundry: Store) -> None:
    _tower(foundry)
    result = cooling.record_test(
        foundry, ACTOR, "WT-1", "CT-1", 8000, 1500, 500, 200, tested_on="2026-12-20"
    )
    assert result["recorded_test"]["verdict"] == "within"
    assert result["tests"][0]["cycles_milli"] == 3000
    assert result["next_test_due_on"] == "2026-12-27"


def test_watch_near_cycles_limit(foundry: Store) -> None:
    _tower(foundry)
    result = cooling.record_test(
        foundry, ACTOR, "WT-1", "CT-1", 8000, 2000, 500, 200, tested_on="2026-12-20"
    )
    assert result["recorded_test"]["verdict"] == "watch"
    assert result["recorded_test"]["flags"] == ["cycles"]


def test_action_when_conductivity_breaches(foundry: Store) -> None:
    _tower(foundry)
    result = cooling.record_test(
        foundry, ACTOR, "WT-1", "CT-1", 8000, 3000, 500, 200, tested_on="2026-12-20"
    )
    assert result["recorded_test"]["verdict"] == "action_required"
    assert "conductivity" in result["recorded_test"]["flags"]
    report = cooling.cooling_report(foundry, "2026-12-21")
    assert [row["code"] for row in report["action_required"]] == ["CT-1"]


def test_ph_outside_window_is_action(foundry: Store) -> None:
    _tower(foundry)
    result = cooling.record_test(
        foundry, ACTOR, "WT-1", "CT-1", 6500, 1500, 500, 200, tested_on="2026-12-20"
    )
    assert result["recorded_test"]["verdict"] == "action_required"
    assert result["recorded_test"]["flags"] == ["ph"]


def test_overdue_and_never_tested_systems(foundry: Store) -> None:
    _tower(foundry)
    cooling.create_system(foundry, ACTOR, "CL-1", "Loop 1", "closed_loop", 8000)
    cooling.record_test(
        foundry, ACTOR, "WT-1", "CT-1", 8000, 1500, 500, 200, tested_on="2026-12-01"
    )
    report = cooling.cooling_report(foundry, "2026-12-20")
    overdue = {row["code"]: row for row in report["overdue_tests"]}
    assert overdue["CT-1"]["days_overdue"] == 12
    assert overdue["CL-1"]["days_overdue"] is None
    assert report["systems"] == 2
    assert report["active"] == 2


def test_treatment_spend_by_kind(foundry: Store) -> None:
    _tower(foundry)
    cooling.record_treatment(
        foundry, ACTOR, "TR-1", "CT-1", "biocide", "2026-12-20", 2500, "litre", 4200
    )
    cooling.record_treatment(
        foundry, ACTOR, "TR-2", "CT-1", "blowdown", "2026-12-21", 900_000, "litre", 0
    )
    system = cooling.get_system(foundry, "CT-1")
    assert system["treatment_count"] == 2
    assert system["treatment_cost_cents"] == 4200
    report = cooling.cooling_report(foundry, "2026-12-22")
    assert report["treatment_cost_cents"] == 4200
    assert report["treatment_spend"][0]["kind"] == "biocide"


def test_retired_system_refuses_tests_and_treatments(foundry: Store) -> None:
    _tower(foundry)
    cooling.set_status(foundry, ACTOR, "CT-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        cooling.record_test(foundry, ACTOR, "WT-1", "CT-1", 8000, 1500, 500, 200)
    with pytest.raises(ConflictError, match="retired"):
        cooling.record_treatment(foundry, ACTOR, "TR-1", "CT-1", "biocide")
    with pytest.raises(ConflictError, match="final"):
        cooling.set_status(foundry, ACTOR, "CT-1", "active")


def test_invalid_limits_refused(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="pH window"):
        cooling.create_system(
            foundry, ACTOR, "CT-9", "Bad", "tower", 1000, ph_min_milli=9000, ph_max_milli=7000
        )
    with pytest.raises(ValidationError, match="cycles limit"):
        cooling.create_system(foundry, ACTOR, "CT-9", "Bad", "tower", 1000, cycles_max_milli=500)


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _tower(foundry)
    cooling.record_test(
        foundry, ACTOR, "WT-1", "CT-1", 8000, 2000, 500, 200, tested_on="2026-12-20"
    )
    cooling.record_treatment(
        foundry, ACTOR, "TR-1", "CT-1", "corrosion_inhibitor", "2026-12-20", 1000, "litre", 3000
    )
    with restored(foundry, tmp_path) as fresh:
        system = cooling.get_system(fresh, "CT-1")
        assert system["latest_verdict"] == "watch"
        assert system["tests"][0]["cycles_milli"] == 4000
        assert system["treatment_cost_cents"] == 3000
