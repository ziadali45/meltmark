"""Noise dosimetry: dose and TWA derive from timed levels against
the criterion and exchange rate recorded on the survey."""

from pathlib import Path

import pytest

from meltmark import noise
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _survey(store: Store, code: str = "NOI-1") -> None:
    noise.create_survey(
        store, ACTOR, code, "fettling shop", "grinding", "op-3", surveyed_on="2027-01-01"
    )


def test_noise_dose_doubles_per_exchange_step(foundry: Store) -> None:
    _survey(foundry)
    noise.record_reading(foundry, ACTOR, "NR-1", "NOI-1", 480, 88)
    reported = noise.report_survey(foundry, ACTOR, "NOI-1")
    assert reported["dose_bp"] == 20_000
    assert reported["twa_db_milli"] == 88_000
    assert reported["verdict"] == "over_dose"
    assert reported["peak_db"] == 88


def test_noise_action_level_at_half_dose(foundry: Store) -> None:
    _survey(foundry)
    noise.record_reading(foundry, ACTOR, "NR-1", "NOI-1", 240, 85)
    noise.record_reading(foundry, ACTOR, "NR-2", "NOI-1", 240, 79)
    reported = noise.report_survey(foundry, ACTOR, "NOI-1")
    # 240/480 at criterion plus 240/1920 two steps below = 62.5% dose.
    assert reported["dose_bp"] == 6_250
    assert reported["verdict"] == "action_level"


def test_noise_report_needs_three_quarter_coverage(foundry: Store) -> None:
    _survey(foundry)
    noise.record_reading(foundry, ACTOR, "NR-1", "NOI-1", 120, 90)
    with pytest.raises(ConflictError, match="three quarters"):
        noise.report_survey(foundry, ACTOR, "NOI-1")
    with pytest.raises(ValidationError, match=r"0\.\.140"):
        noise.record_reading(foundry, ACTOR, "NR-2", "NOI-1", 60, 141)
    with pytest.raises(ValidationError, match="exchange rate"):
        noise.create_survey(foundry, ACTOR, "NOI-2", "bay", "furnace", "op-1", exchange_db=4)


def test_noise_report_ranks_areas_and_tasks(foundry: Store) -> None:
    _survey(foundry)
    noise.record_reading(foundry, ACTOR, "NR-1", "NOI-1", 480, 88)
    noise.report_survey(foundry, ACTOR, "NOI-1")
    report = noise.noise_report(foundry)
    assert report["reported"] == 1
    assert report["over_dose"] == 1
    assert report["avg_dose_bp"] == 20_000
    assert report["by_area"][0]["area"] == "fettling shop"
    assert report["worst_task"] == {"task": "grinding", "avg_dose_bp": 20_000}
    assert [s["code"] for s in noise.list_surveys(foundry, task="grinding")] == ["NOI-1"]


def test_noise_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _survey(foundry)
    noise.record_reading(foundry, ACTOR, "NR-1", "NOI-1", 480, 82)
    noise.report_survey(foundry, ACTOR, "NOI-1")
    with restored(foundry, tmp_path) as fresh:
        survey = noise.get_survey(fresh, "NOI-1")
        assert survey["dose_bp"] == 5_000
        assert survey["verdict"] == "action_level"
        assert survey["sampled_minutes"] == 480
