"""Induction coils: health verdicts, insulation trend, overdue
tests and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import coils
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _coil(store: Store) -> None:
    coils.register_coil(store, ACTOR, "IC-1", "F1", 18, 750_000)


def test_healthy_test(foundry: Store) -> None:
    _coil(foundry)
    result = coils.record_test(
        foundry,
        ACTOR,
        "CT-1",
        "IC-1",
        5000,
        outlet_temp_c=45,
        inlet_temp_c=30,
        tested_on="2026-12-20",
    )
    assert result["recorded_test"]["verdict"] == "healthy"
    assert result["next_test_due_on"] == "2027-01-19"


def test_low_insulation_action(foundry: Store) -> None:
    _coil(foundry)
    result = coils.record_test(foundry, ACTOR, "CT-1", "IC-1", 500, outlet_temp_c=45)
    assert result["recorded_test"]["verdict"] == "action_required"
    assert result["recorded_test"]["flags"] == ["insulation"]
    report = coils.coil_report(foundry, "2026-12-21")
    assert [row["code"] for row in report["action_required"]] == ["IC-1"]


def test_falling_insulation_trend(foundry: Store) -> None:
    _coil(foundry)
    coils.record_test(foundry, ACTOR, "CT-1", "IC-1", 10000, tested_on="2026-10-01")
    coils.record_test(foundry, ACTOR, "CT-2", "IC-1", 4000, tested_on="2026-12-01")
    row = coils.coil(foundry, "IC-1")
    assert row["insulation_trend_bp"] == -6000
    report = coils.coil_report(foundry, "2026-12-20")
    assert [entry["code"] for entry in report["falling_insulation"]] == ["IC-1"]


def test_outlet_below_inlet_refused(foundry: Store) -> None:
    _coil(foundry)
    with pytest.raises(ValidationError, match="below inlet"):
        coils.record_test(foundry, ACTOR, "CT-1", "IC-1", 5000, outlet_temp_c=25, inlet_temp_c=30)


def test_repair_totals(foundry: Store) -> None:
    _coil(foundry)
    coils.record_repair(
        foundry,
        ACTOR,
        "CR-1",
        "IC-1",
        "re-insulated turn 4",
        cost_cents=25000,
        downtime_minutes=180,
    )
    row = coils.coil(foundry, "IC-1")
    assert row["repair_cost_cents"] == 25000
    assert row["repair_downtime_minutes"] == 180


def test_retired_coil_closed(foundry: Store) -> None:
    _coil(foundry)
    coils.set_coil_status(foundry, ACTOR, "IC-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        coils.record_test(foundry, ACTOR, "CT-1", "IC-1", 5000)
    with pytest.raises(ConflictError, match="final"):
        coils.set_coil_status(foundry, ACTOR, "IC-1", "in_service")


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _coil(foundry)
    coils.record_test(foundry, ACTOR, "CT-1", "IC-1", 5000, tested_on="2026-12-20")
    coils.record_repair(foundry, ACTOR, "CR-1", "IC-1", "hose replaced", cost_cents=3000)
    with restored(foundry, tmp_path) as fresh:
        row = coils.coil(fresh, "IC-1")
        assert row["latest_verdict"] == "healthy"
        assert row["repair_cost_cents"] == 3000
        assert row["test_count"] == 1
