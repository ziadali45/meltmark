"""Heat stress: the WBGT limit follows metabolic category and
acclimatisation, and the verdict derives from timed readings."""

from pathlib import Path

import pytest

from meltmark import heat_stress
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _survey(store: Store, code: str = "HS-1", acclimatised: bool = True) -> None:
    heat_stress.create_survey(
        store,
        ACTOR,
        code,
        "melt shop",
        "heavy",
        "op-9",
        surveyed_on="2027-01-01",
        acclimatised=acclimatised,
    )


def test_heat_limit_drops_until_acclimatised(foundry: Store) -> None:
    _survey(foundry)
    assert heat_stress.get_survey(foundry, "HS-1")["limit_wbgt_milli"] == 26_000
    _survey(foundry, "HS-2", acclimatised=False)
    assert heat_stress.get_survey(foundry, "HS-2")["limit_wbgt_milli"] == 23_500
    assert heat_stress.category_limit("light", True) == 30_000


def test_heat_average_weights_readings_by_minutes(foundry: Store) -> None:
    _survey(foundry)
    heat_stress.record_reading(foundry, ACTOR, "HR-1", "HS-1", 360, 27_000, "furnace")
    heat_stress.record_reading(foundry, ACTOR, "HR-2", "HS-1", 120, 24_000, "rest area")
    reported = heat_stress.report_survey(foundry, ACTOR, "HS-1")
    assert reported["avg_wbgt_milli"] == 26_250
    assert reported["verdict"] == "over_limit"
    assert reported["peak_wbgt_milli"] == 27_000


def test_heat_near_limit_within_one_degree(foundry: Store) -> None:
    _survey(foundry)
    heat_stress.record_reading(foundry, ACTOR, "HR-1", "HS-1", 480, 25_500)
    reported = heat_stress.report_survey(foundry, ACTOR, "HS-1")
    assert reported["verdict"] == "near_limit"


def test_heat_report_needs_three_quarter_coverage(foundry: Store) -> None:
    _survey(foundry)
    heat_stress.record_reading(foundry, ACTOR, "HR-1", "HS-1", 120, 25_000)
    with pytest.raises(ConflictError, match="three quarters"):
        heat_stress.report_survey(foundry, ACTOR, "HS-1")
    with pytest.raises(ValidationError, match="milli-C"):
        heat_stress.record_reading(foundry, ACTOR, "HR-2", "HS-1", 60, 60_000)


def test_heat_report_ranks_areas_and_categories(foundry: Store) -> None:
    _survey(foundry)
    heat_stress.record_reading(foundry, ACTOR, "HR-1", "HS-1", 480, 27_000)
    heat_stress.report_survey(foundry, ACTOR, "HS-1")
    report = heat_stress.heat_stress_report(foundry)
    assert report["reported"] == 1
    assert report["over_limit"] == 1
    assert report["avg_wbgt_milli"] == 27_000
    assert report["by_area"][0]["area"] == "melt shop"
    assert report["worst_category"] == {"category": "heavy", "avg_wbgt_milli": 27_000}
    assert [s["code"] for s in heat_stress.list_surveys(foundry, category="heavy")] == ["HS-1"]


def test_heat_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _survey(foundry, acclimatised=False)
    heat_stress.record_reading(foundry, ACTOR, "HR-1", "HS-1", 480, 24_000)
    heat_stress.report_survey(foundry, ACTOR, "HS-1")
    with restored(foundry, tmp_path) as fresh:
        survey = heat_stress.get_survey(fresh, "HS-1")
        assert survey["avg_wbgt_milli"] == 24_000
        assert survey["verdict"] == "over_limit"
        assert survey["acclimatised"] == 0
