"""Burners: excess-air derivation, flue verdicts, safeguard
firing gate, overdue tests and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import burners
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _burner(store: Store) -> None:
    burners.create_burner(
        store, ACTOR, "B-1", "Burner 1", "recuperative", 500_000, furnace_code="F1"
    )


def test_excess_air_relation() -> None:
    assert burners.excess_air_bp(0) == 0
    assert burners.excess_air_bp(300) == 1666
    assert burners.excess_air_bp(1050) == 10000


def test_efficient_flue_reading(foundry: Store) -> None:
    _burner(foundry)
    result = burners.record_flue_reading(
        foundry, ACTOR, "FR-1", "B-1", 300, co_ppm=20, flue_temp_c=450, read_on="2026-12-20"
    )
    assert result["recorded_reading"]["verdict"] == "efficient"
    assert result["latest_excess_air_bp"] == 1666


def test_co_breach_is_unsafe(foundry: Store) -> None:
    _burner(foundry)
    result = burners.record_flue_reading(
        foundry, ACTOR, "FR-1", "B-1", 300, co_ppm=250, read_on="2026-12-20"
    )
    assert result["recorded_reading"]["verdict"] == "unsafe"
    report = burners.burner_report(foundry, "2026-12-21")
    assert [row["code"] for row in report["flagged_flue"]] == ["B-1"]


def test_oxygen_outside_window_inefficient(foundry: Store) -> None:
    _burner(foundry)
    high = burners.record_flue_reading(foundry, ACTOR, "FR-1", "B-1", 800)
    assert high["recorded_reading"]["verdict"] == "inefficient"
    assert high["recorded_reading"]["flags"] == ["oxygen_high"]
    low = burners.record_flue_reading(foundry, ACTOR, "FR-2", "B-1", 50)
    assert low["recorded_reading"]["flags"] == ["oxygen_low"]


def test_failed_safeguard_blocks_firing(foundry: Store) -> None:
    _burner(foundry)
    burners.record_safety_test(
        foundry, ACTOR, "ST-1", "B-1", "flame_failure", "fail", tested_on="2026-12-20"
    )
    with pytest.raises(ConflictError, match="may not fire"):
        burners.set_burner_status(foundry, ACTOR, "B-1", "firing")
    burners.record_safety_test(
        foundry, ACTOR, "ST-2", "B-1", "flame_failure", "pass", tested_on="2026-12-21"
    )
    firing = burners.set_burner_status(foundry, ACTOR, "B-1", "firing")
    assert firing["status"] == "firing"


def test_safety_due_date_and_overdue_report(foundry: Store) -> None:
    _burner(foundry)
    result = burners.record_safety_test(
        foundry, ACTOR, "ST-1", "B-1", "valve_proving", "pass", tested_on="2026-09-01"
    )
    assert result["next_safety_due_on"] == "2026-11-30"
    report = burners.burner_report(foundry, "2026-12-20")
    assert report["overdue_safety_tests"][0]["days_overdue"] == 20


def test_invalid_oxygen_refused(foundry: Store) -> None:
    _burner(foundry)
    with pytest.raises(ValidationError, match="oxygen must be"):
        burners.record_flue_reading(foundry, ACTOR, "FR-1", "B-1", 2100)
    with pytest.raises(ValidationError, match="oxygen window"):
        burners.create_burner(
            foundry,
            ACTOR,
            "B-9",
            "Bad",
            "premix",
            1000,
            oxygen_min_bp=500,
            oxygen_max_bp=400,
        )


def test_retired_burner_closed(foundry: Store) -> None:
    _burner(foundry)
    burners.set_burner_status(foundry, ACTOR, "B-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        burners.record_flue_reading(foundry, ACTOR, "FR-1", "B-1", 300)
    with pytest.raises(ConflictError, match="final"):
        burners.set_burner_status(foundry, ACTOR, "B-1", "standby")


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _burner(foundry)
    burners.record_flue_reading(foundry, ACTOR, "FR-1", "B-1", 300, co_ppm=20, read_on="2026-12-20")
    burners.record_safety_test(
        foundry, ACTOR, "ST-1", "B-1", "purge_timer", "pass", tested_on="2026-12-20"
    )
    with restored(foundry, tmp_path) as fresh:
        burner = burners.get_burner(fresh, "B-1")
        assert burner["latest_verdict"] == "efficient"
        assert burner["safety_test_count"] == 1
        assert burner["next_safety_due_on"] == "2027-03-20"
