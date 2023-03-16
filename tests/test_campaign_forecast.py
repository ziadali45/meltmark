import pytest

from meltmark import campaign_forecast, campaign_life, campaigns, heats
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _campaign(store: Store) -> None:
    seed_foundry(store)
    limits = {"max_days": 365, "heat_limit": 10, "min_thickness_tenth_mm": 400}
    campaigns.start_campaign(store, ACTOR, "FC-1", "F1", "2026-12-01", **limits)


def test_forecast_projects_lining_and_heat_limits(store: Store) -> None:
    _campaign(store)
    campaign_life.record_lining_reading(store, ACTOR, "LR-1", "FC-1", "sidewall", 900, "2026-12-01")
    campaign_life.record_lining_reading(store, ACTOR, "LR-2", "FC-1", "sidewall", 800, "2026-12-11")
    heats.transition(store, ACTOR, "H-1", "melted")
    result = campaign_forecast.forecast(store, "FC-1", "2026-12-11")
    assert result["campaign_code"] == "FC-1"
    assert result["furnace_code"] == "F1"
    location = result["locations"][0]
    assert location["location"] == "sidewall"
    assert location["readings"] == 2
    assert location["span_days"] == 10
    assert location["wear_tenth_mm"] == 100
    assert location["wear_per_day_milli_tenth_mm"] == 10_000
    assert location["days_to_minimum"] == 40
    assert location["projected_min_on"] == "2027-01-20"
    heat = result["heat_projection"]
    assert heat["heats_in_campaign"] == 1
    assert heat["age_days"] == 10
    assert heat["heats_per_day_milli"] == 100
    assert heat["days_to_limit"] == 90
    assert heat["projected_limit_on"] == "2027-03-11"
    assert result["binding_projection_on"] == "2027-01-20"


def test_forecast_without_rates_guesses_nothing(store: Store) -> None:
    _campaign(store)
    campaign_life.record_lining_reading(store, ACTOR, "LR-1", "FC-1", "bottom", 900, "2026-12-01")
    result = campaign_forecast.forecast(store, "FC-1", "2026-12-11")
    location = result["locations"][0]
    assert location["wear_per_day_milli_tenth_mm"] is None
    assert location["projected_min_on"] is None
    assert location["days_to_minimum"] is None
    assert result["heat_projection"]["heats_per_day_milli"] == 0
    assert result["heat_projection"]["projected_limit_on"] is None
    assert result["binding_projection_on"] is None
    with pytest.raises(ValidationError, match="as of"):
        campaign_forecast.forecast(store, "FC-1", "11/12/2026")


def test_forecast_tripped_limits_project_today(store: Store) -> None:
    _campaign(store)
    campaign_life.record_lining_reading(store, ACTOR, "LR-1", "FC-1", "sidewall", 900, "2026-12-01")
    campaign_life.record_lining_reading(store, ACTOR, "LR-2", "FC-1", "sidewall", 380, "2026-12-11")
    result = campaign_forecast.forecast(store, "FC-1", "2026-12-11")
    location = result["locations"][0]
    assert location["days_to_minimum"] == 0
    assert location["projected_min_on"] == "2026-12-11"
    assert result["binding_projection_on"] == "2026-12-11"
    assert result["min_thickness_tenth_mm"] == 400
