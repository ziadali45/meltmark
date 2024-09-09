"""Heat sequencing: changeover pricing, proposed order grouping,
lining shortfall and campaign days."""

import pytest

from meltmark import alloys, furnaces, heat_sequence, heats
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR


def _planned(store: Store) -> None:
    alloys.create_alloy(store, ACTOR, "GJL250", "Grey iron", "iron", 1200, 1400)
    alloys.create_alloy(store, ACTOR, "GS400", "Ductile iron", "iron", 1300, 1450)
    alloys.create_alloy(store, ACTOR, "A356", "Aluminium", "aluminium", 700, 750)
    furnaces.create_furnace(store, ACTOR, "F1", "Induction 1", "induction", 1_000_000, 3)
    # Interleaved alloys: iron, aluminium, iron, aluminium, ductile.
    heats.create_heat(store, ACTOR, "H-1", "F1", "GJL250")
    heats.create_heat(store, ACTOR, "H-2", "F1", "A356")
    heats.create_heat(store, ACTOR, "H-3", "F1", "GJL250")
    heats.create_heat(store, ACTOR, "H-4", "F1", "A356")
    heats.create_heat(store, ACTOR, "H-5", "F1", "GS400")


def test_sequence_saves_changeovers(store: Store) -> None:
    _planned(store)
    report = heat_sequence.sequence_report(store, "F1")
    (furnace,) = report["furnaces"]
    assert furnace["planned_heats"] == 5
    assert furnace["distinct_alloys"] == 3
    assert furnace["current"]["changeovers"] == 4
    assert furnace["proposed"]["changeovers"] == 2
    assert furnace["minutes_saved"] > 0
    # Proposed groups by family then melt temperature.
    assert furnace["proposed_order"] == ["H-2", "H-4", "H-1", "H-3", "H-5"]


def test_lining_shortfall_named(store: Store) -> None:
    _planned(store)
    report = heat_sequence.sequence_report(store, "F1")
    furnace = report["furnaces"][0]
    assert furnace["lining_remaining_heats"] == 3
    assert furnace["lining_shortfall"] == 2


def test_campaign_plan(store: Store) -> None:
    _planned(store)
    plan = heat_sequence.campaign_plan(store, "F1", heats_per_day=2)
    assert plan["days_to_clear"] == 3
    assert plan["lining_shortfall"] == 2
    with pytest.raises(ValidationError, match="no planned heats"):
        heat_sequence.campaign_plan(store, "F9", heats_per_day=2)


def test_empty_report(store: Store) -> None:
    report = heat_sequence.sequence_report(store)
    assert report["furnaces"] == []
    assert report["planned_heats"] == 0
    assert report["minutes_saved"] == 0
