"""The worker exposure register gathers every hygiene area for
one person, with over-limit counts kept explicit."""

import pytest

from meltmark import exposure, noise, respirator, silica, specs
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_worker_register_gathers_all_areas(foundry: Store) -> None:
    silica.create_sample(
        foundry,
        ACTOR,
        "SIL-1",
        "shakeout bay",
        "shakeout",
        "op-7",
        sampled_on="2027-01-01",
    )
    silica.record_reading(foundry, ACTOR, "SR-1", "SIL-1", 480, 80)
    silica.report_sample(foundry, ACTOR, "SIL-1")
    noise.create_survey(
        foundry,
        ACTOR,
        "NOI-1",
        "shakeout bay",
        "shakeout",
        "op-7",
        surveyed_on="2027-01-02",
    )
    noise.record_reading(foundry, ACTOR, "NR-1", "NOI-1", 480, 79)
    noise.report_survey(foundry, ACTOR, "NOI-1")
    respirator.create_fit_test(
        foundry, ACTOR, "FIT-1", "op-7", "MaskPro 2000", tested_on="2027-01-03"
    )
    for index, exercise in enumerate(specs.FIT_EXERCISES[:4]):
        respirator.record_exercise(foundry, ACTOR, f"FE-{index}", "FIT-1", exercise, fit_factor=200)
    respirator.report_fit_test(foundry, ACTOR, "FIT-1")

    register = exposure.worker_register(foundry, "op-7")
    assert register["worker"] == "op-7"
    assert register["silica_samples"][0]["verdict"] == "over_limit"
    assert register["noise_surveys"][0]["verdict"] == "within"
    assert register["heat_stress_surveys"] == []
    assert register["latest_fit_test"]["verdict"] == "pass"
    assert register["over_limit_counts"] == {"silica": 1, "noise": 0, "heat_stress": 0}
    assert register["any_over_limit"] is True


def test_worker_register_empty_worker_is_explicit(foundry: Store) -> None:
    register = exposure.worker_register(foundry, "op-99")
    assert register["silica_samples"] == []
    assert register["latest_fit_test"] is None
    assert register["any_over_limit"] is False
    with pytest.raises(ValidationError, match="must not be empty"):
        exposure.worker_register(foundry, "  ")


def test_area_summary_ranks_worst_area_first(foundry: Store) -> None:
    silica.create_sample(
        foundry,
        ACTOR,
        "SIL-1",
        "shakeout bay",
        "shakeout",
        "op-7",
        sampled_on="2027-01-01",
    )
    silica.record_reading(foundry, ACTOR, "SR-1", "SIL-1", 480, 80)
    silica.report_sample(foundry, ACTOR, "SIL-1")
    summary = exposure.area_summary(foundry)
    assert summary["worst_area"]["area"] == "shakeout bay"
    assert summary["worst_area"]["silica"] == 1
    assert summary["worst_area"]["over"] == 1
