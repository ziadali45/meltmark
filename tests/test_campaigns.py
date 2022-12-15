import pytest

from meltmark import campaign_life, campaigns, furnaces, heats
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _campaign(store: Store) -> None:
    seed_foundry(store)
    campaigns.create_refractory(
        store, ACTOR, "REF-1", "Alumina castable", "castable", cost_cents_per_kg=320
    )
    campaigns.start_campaign(
        store,
        ACTOR,
        "FC-1",
        "F1",
        "2026-12-01",
        heat_limit=2,
        min_thickness_tenth_mm=400,
        max_days=90,
    )


def test_campaign_consumption_cost_and_heats(store: Store) -> None:
    _campaign(store)
    with pytest.raises(ConflictError, match="already has active campaign FC-1"):
        campaigns.start_campaign(store, ACTOR, "FC-2", "F1", "2026-12-02")
    after_use = campaign_life.record_consumption(
        store, ACTOR, "RC-1", "FC-1", "REF-1", "reline", 250_000, "2026-12-01"
    )
    assert after_use["refractory_g"] == 250_000
    assert after_use["refractory_cost_cents"] == 80_000
    assert after_use["heats_in_campaign"] == 0
    heats.transition(store, ACTOR, "H-1", "melted")
    campaign = campaigns.get_campaign(store, "FC-1")
    assert campaign["heats_in_campaign"] == 1
    assert campaign["cost_per_heat_milli_cents"] == 80_000_000
    material = campaigns.get_refractory(store, "REF-1")
    assert material["consumed_g"] == 250_000
    by_kind = campaigns.refractory_by_kind(store)
    assert by_kind[0]["material_kind"] == "castable"
    assert by_kind[0]["consumed_cost_cents"] == 80_000


def test_lining_wear_and_end_criteria(store: Store) -> None:
    _campaign(store)
    campaign_life.record_lining_reading(store, ACTOR, "LR-1", "FC-1", "sidewall", 900, "2026-12-01")
    status = campaign_life.record_lining_reading(
        store, ACTOR, "LR-2", "FC-1", "sidewall", 380, "2026-12-20"
    )
    assert status["thinnest_tenth_mm"] == 380
    assert status["locations"][0]["wear_tenth_mm"] == 520
    criteria = campaign_life.end_criteria(store, "FC-1", as_of="2026-12-20")
    assert criteria["age_days"] == 19
    assert criteria["should_end"] is True
    tripped = [row["criterion"] for row in criteria["criteria"] if row["tripped"]]
    assert tripped == ["lining_thin"]
    ended = campaign_life.end_campaign(store, ACTOR, "FC-1", "2026-12-21", "lining_thin")
    assert ended["status"] == "ended"
    assert ended["end_reason"] == "lining_thin"
    with pytest.raises(ConflictError, match="has ended"):
        campaign_life.record_consumption(
            store, ACTOR, "RC-9", "FC-1", "REF-1", "patch", 1_000, "2026-12-22"
        )
    restarted = campaigns.start_campaign(store, ACTOR, "FC-2", "F1", "2026-12-22")
    assert restarted["status"] == "active"


def test_power_readings_require_a_measurement(store: Store) -> None:
    seed_foundry(store)
    reading = campaign_life.record_power_reading(
        store,
        ACTOR,
        "PR-1",
        "F1",
        "coil",
        "2026-12-20T08:00:00+00:00",
        heat_code="H-1",
        voltage_v=575,
        current_tenth_a=12_500,
        power_tenth_kw=6_200,
        frequency_hz=500,
    )
    assert reading["furnace_code"] == "F1"
    assert reading["heat_code"] == "H-1"
    assert reading["power_tenth_kw"] == 6_200
    with pytest.raises(ValidationError, match="at least one measured"):
        campaign_life.record_power_reading(
            store, ACTOR, "PR-2", "F1", "coil", "2026-12-20T09:00:00+00:00"
        )
    with pytest.raises(ValidationError, match="must not be negative"):
        campaign_life.record_power_reading(
            store, ACTOR, "PR-3", "F1", "coil", "2026-12-20T09:00:00+00:00", voltage_v=-1
        )


def test_refractory_retirement_and_campaign_validation(store: Store) -> None:
    seed_foundry(store)
    campaigns.create_refractory(store, ACTOR, "REF-1", "Brick", "brick")
    campaigns.retire_refractory(store, ACTOR, "REF-1")
    assert campaigns.list_refractory(store, "active") == []
    with pytest.raises(ConflictError, match="already retired"):
        campaigns.retire_refractory(store, ACTOR, "REF-1")
    with pytest.raises(ValidationError, match="heat limit must be positive"):
        campaigns.start_campaign(store, ACTOR, "FC-1", "F1", "2026-12-01", heat_limit=0)
    furnaces.set_status(store, ACTOR, "F1", "retired")
    with pytest.raises(ConflictError, match="furnace F1 is retired"):
        campaigns.start_campaign(store, ACTOR, "FC-1", "F1", "2026-12-01")
