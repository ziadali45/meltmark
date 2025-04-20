"""Quench: bath verdicts, load density, overdue tests and
bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import quench
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _tank(store: Store) -> None:
    quench.create_tank(
        store,
        ACTOR,
        "QT-1",
        "Oil tank 1",
        "oil",
        8000,
        agitation_min_litres_min=200,
    )


def test_within_bath_verdict(foundry: Store) -> None:
    _tank(foundry)
    result = quench.record_test(
        foundry, ACTOR, "QTEST-1", "QT-1", 60, agitation_litres_min=300, tested_on="2026-12-20"
    )
    assert result["recorded_test"]["verdict"] == "within"
    assert result["next_test_due_on"] == "2026-12-27"


def test_hot_bath_action(foundry: Store) -> None:
    _tank(foundry)
    result = quench.record_test(foundry, ACTOR, "QTEST-1", "QT-1", 95, agitation_litres_min=300)
    assert result["recorded_test"]["verdict"] == "action_required"
    assert result["recorded_test"]["flags"] == ["temperature"]
    report = quench.quench_report(foundry, "2026-12-21")
    assert [row["code"] for row in report["action_required"]] == ["QT-1"]


def test_low_agitation_action(foundry: Store) -> None:
    _tank(foundry)
    result = quench.record_test(foundry, ACTOR, "QTEST-1", "QT-1", 60, agitation_litres_min=50)
    assert result["recorded_test"]["flags"] == ["agitation"]


def test_load_density_and_overload(foundry: Store) -> None:
    _tank(foundry)
    normal = quench.record_load(
        foundry, ACTOR, "QL-1", "QT-1", "P-100", 2000, 850, loaded_on="2026-12-20"
    )
    assert normal["recorded_load"]["load_density_milli_kg_per_litre"] == 250
    assert normal["recorded_load"]["overloaded"] is False
    heavy = quench.record_load(
        foundry, ACTOR, "QL-2", "QT-1", "P-200", 6000, 850, loaded_on="2026-12-20"
    )
    assert heavy["recorded_load"]["overloaded"] is True
    assert heavy["loaded_mass_kg"] == 8000


def test_load_refused_out_of_service(foundry: Store) -> None:
    _tank(foundry)
    quench.set_tank_status(foundry, ACTOR, "QT-1", "maintenance")
    with pytest.raises(ConflictError, match="in_service"):
        quench.record_load(foundry, ACTOR, "QL-1", "QT-1", "P-100", 100, 850)


def test_overdue_bath_test(foundry: Store) -> None:
    _tank(foundry)
    quench.record_test(
        foundry, ACTOR, "QTEST-1", "QT-1", 60, agitation_litres_min=300, tested_on="2026-12-01"
    )
    report = quench.quench_report(foundry, "2026-12-20")
    assert report["overdue_tests"][0]["days_overdue"] == 12


def test_invalid_windows_refused(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="temperature window"):
        quench.create_tank(foundry, ACTOR, "QT-9", "Bad", "oil", 1000, temp_min_c=90, temp_max_c=40)
    with pytest.raises(ValidationError, match="concentration window"):
        quench.create_tank(
            foundry,
            ACTOR,
            "QT-9",
            "Bad",
            "polymer",
            1000,
            concentration_min_bp=2000,
            concentration_max_bp=1000,
        )


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _tank(foundry)
    quench.record_test(
        foundry, ACTOR, "QTEST-1", "QT-1", 60, agitation_litres_min=300, tested_on="2026-12-20"
    )
    quench.record_load(foundry, ACTOR, "QL-1", "QT-1", "P-100", 2000, 850)
    with restored(foundry, tmp_path) as fresh:
        tank = quench.get_tank(fresh, "QT-1")
        assert tank["latest_verdict"] == "within"
        assert tank["loaded_mass_kg"] == 2000
        assert tank["load_count"] == 1
