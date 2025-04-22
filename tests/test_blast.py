"""Shot blast: profile verdicts, media consumption, retired
guards and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import blast
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _machine(store: Store) -> None:
    blast.register_machine(
        store,
        ACTOR,
        "BM-1",
        "Wheel 1",
        "wheel",
        "steel_shot",
        1200,
        wheel_kw_milli=15_000,
        profile_min_milli_mm=40,
        profile_max_milli_mm=90,
    )


def test_profile_inside_window_passes(foundry: Store) -> None:
    _machine(foundry)
    result = blast.record_run(
        foundry, ACTOR, "BR-1", "BM-1", "P-100", 500, 45, "sa2_5", profile_milli_mm=65
    )
    assert result["recorded_run"]["verdict"] == "pass"
    assert result["blasted_quantity"] == 500


def test_profile_outside_window_fails(foundry: Store) -> None:
    _machine(foundry)
    result = blast.record_run(
        foundry, ACTOR, "BR-1", "BM-1", "P-100", 500, 45, "sa2_5", profile_milli_mm=120
    )
    assert result["recorded_run"]["verdict"] == "fail"
    report = blast.blast_report(foundry)
    assert report["failed_runs"] == 1


def test_media_consumption_rate(foundry: Store) -> None:
    _machine(foundry)
    blast.record_run(foundry, ACTOR, "BR-1", "BM-1", "P-100", 2000, 90, "sa2")
    blast.top_up_media(foundry, ACTOR, "MT-1", "BM-1", 100, cost_cents=9000)
    report = blast.blast_report(foundry)
    assert report["media_topup_kg"] == 100
    assert report["media_cost_cents"] == 9000
    assert report["per_machine"][0]["media_kg_per_1000_units_milli"] == 50_000


def test_retired_machine_closed(foundry: Store) -> None:
    _machine(foundry)
    blast.set_machine_status(foundry, ACTOR, "BM-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        blast.record_run(foundry, ACTOR, "BR-1", "BM-1", "P-100", 10, 5, "sa2")
    with pytest.raises(ConflictError, match="final"):
        blast.set_machine_status(foundry, ACTOR, "BM-1", "running")


def test_invalid_profile_window_refused(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="profile window"):
        blast.register_machine(
            foundry,
            ACTOR,
            "BM-9",
            "Bad",
            "wheel",
            "steel_shot",
            1200,
            profile_min_milli_mm=90,
            profile_max_milli_mm=40,
        )


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _machine(foundry)
    blast.record_run(foundry, ACTOR, "BR-1", "BM-1", "P-100", 500, 45, "sa2_5", profile_milli_mm=65)
    blast.top_up_media(foundry, ACTOR, "MT-1", "BM-1", 100, cost_cents=9000)
    with restored(foundry, tmp_path) as fresh:
        row = blast.machine(fresh, "BM-1")
        assert row["run_count"] == 1
        assert row["media_topup_kg"] == 100
        assert row["runs"][0]["verdict"] == "pass"
