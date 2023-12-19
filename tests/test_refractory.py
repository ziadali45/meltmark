"""Refractory lining campaigns: one active campaign per asset, wear
readings flagged at the minimum, patches extending the rating, and
cost per heat on closed campaigns."""

from pathlib import Path

import pytest

from meltmark import refractory
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _start(store: Store, code: str = "LC-1") -> None:
    refractory.start_campaign(
        store,
        ACTOR,
        code,
        "furnace",
        "F1",
        "silica",
        200,
        300,
        80,
        installed_on="2027-01-01",
        install_cost_cents=500_000,
    )


def _bump_heats(store: Store, heats: int) -> None:
    store.conn.execute(
        "UPDATE furnaces SET lining_heats = lining_heats + ? WHERE code = 'F1'",
        (heats,),
    )
    store.conn.commit()


def test_campaign_lifecycle(foundry: Store) -> None:
    _start(foundry)
    campaign = refractory.get_campaign(foundry, "LC-1")
    assert campaign["status"] == "active"
    assert campaign["heats_served"] == 0
    assert campaign["heats_remaining"] == 200
    with pytest.raises(ConflictError, match="already has an active"):
        _start(foundry, "LC-2")
    _bump_heats(foundry, 150)
    campaign = refractory.get_campaign(foundry, "LC-1")
    assert campaign["heats_served"] == 150
    assert campaign["life_used_bp"] == 7_500
    refractory.record_patch(
        foundry,
        ACTOR,
        "LP-1",
        "LC-1",
        "gunning",
        "slag_line",
        material_kg=120,
        life_extension_heats=40,
        cost_cents=30_000,
    )
    campaign = refractory.get_campaign(foundry, "LC-1")
    assert campaign["effective_rated_heats"] == 240
    assert campaign["patch_cost_cents"] == 30_000
    ended = refractory.end_campaign(foundry, ACTOR, "LC-1", "relined")
    assert ended["status"] == "relined"
    with pytest.raises(ConflictError, match="only active"):
        refractory.record_wear_check(foundry, ACTOR, "LW-9", "LC-1", "bottom", 100)
    _start(foundry, "LC-3")


def test_wear_checks_and_forecast(foundry: Store) -> None:
    _start(foundry)
    first = refractory.record_wear_check(
        foundry, ACTOR, "LW-1", "LC-1", "slag_line", 300, checked_on="2027-01-02"
    )
    assert first["below_minimum"] is False
    _bump_heats(foundry, 100)
    second = refractory.record_wear_check(
        foundry, ACTOR, "LW-2", "LC-1", "slag_line", 190, checked_on="2027-03-01"
    )
    assert second["below_minimum"] is False
    forecast = refractory.wear_forecast(foundry, "LC-1")
    zone = forecast["zones"][0]
    assert zone["wear_mm_per_100_heats"] == 110
    assert zone["heats_to_minimum"] == 100
    assert forecast["limiting_zone"]["zone"] == "slag_line"
    low = refractory.record_wear_check(
        foundry, ACTOR, "LW-3", "LC-1", "bottom", 70, checked_on="2027-03-02"
    )
    assert low["below_minimum"] is True
    report = refractory.lining_report(foundry)
    assert report["zones_below_minimum"][0]["zone"] == "bottom"
    with pytest.raises(ValidationError, match="exceeds the installed"):
        refractory.record_wear_check(foundry, ACTOR, "LW-4", "LC-1", "roof", 400)


def test_validation_and_close_reasons(foundry: Store) -> None:
    with pytest.raises(ValidationError):
        refractory.start_campaign(foundry, ACTOR, "LC-X", "furnace", "F1", "silica", 200, 80, 80)
    _start(foundry)
    with pytest.raises(ValidationError, match="needs an end reason"):
        refractory.end_campaign(foundry, ACTOR, "LC-1", "failed")
    _bump_heats(foundry, 50)
    refractory.end_campaign(
        foundry, ACTOR, "LC-1", "failed", reason="breakout", ended_on="2027-02-01"
    )
    report = refractory.lining_report(foundry)
    closed = report["closed_campaigns"][0]
    assert closed["heats_served"] == 50
    assert closed["cost_per_heat_cents"] == 10_000


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _start(foundry)
    refractory.record_wear_check(foundry, ACTOR, "LW-1", "LC-1", "spout", 280)
    refractory.record_patch(
        foundry, ACTOR, "LP-1", "LC-1", "trowel", "spout", life_extension_heats=10
    )
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        campaign = refractory.get_campaign(fresh, "LC-1")
        assert campaign["material"] == "silica"
        assert len(campaign["wear_checks"]) == 1
        assert campaign["effective_rated_heats"] == 210
    finally:
        fresh.close()
