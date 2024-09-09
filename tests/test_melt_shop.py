"""Melt-shop report: utilisation, unscheduled planned heats,
alloy changeovers in booked sequence."""

import pytest

from meltmark import alloys, furnaces, heats, melt_shop, scheduling
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR

SINCE = "2027-02-01T00:00:00+00:00"
UNTIL = "2027-02-02T00:00:00+00:00"


def _shop(store: Store) -> None:
    alloys.create_alloy(store, ACTOR, "GJL250", "Grey iron", "iron")
    alloys.create_alloy(store, ACTOR, "GJS400", "Ductile iron", "iron")
    furnaces.create_furnace(store, ACTOR, "F1", "Induction 1", "induction", 5_000_000)
    furnaces.create_furnace(store, ACTOR, "F2", "Induction 2", "induction", 3_000_000)
    heats.create_heat(store, ACTOR, "H-1", "F1", "GJL250")
    heats.create_heat(store, ACTOR, "H-2", "F1", "GJS400")
    heats.create_heat(store, ACTOR, "H-3", "F1", "GJL250")
    scheduling.book_entry(
        store,
        ACTOR,
        "SE-1",
        "heat",
        "2027-02-01T06:00:00+00:00",
        "2027-02-01T10:00:00+00:00",
        heat_code="H-1",
    )
    scheduling.book_entry(
        store,
        ACTOR,
        "SE-2",
        "heat",
        "2027-02-01T10:00:00+00:00",
        "2027-02-01T14:00:00+00:00",
        heat_code="H-2",
    )


def test_utilisation_and_changeovers(store: Store) -> None:
    _shop(store)
    report = melt_shop.melt_shop_report(store, SINCE, UNTIL)
    f1 = next(row for row in report["furnaces"] if row["code"] == "F1")
    assert f1["booked_minutes"] == 480
    assert f1["utilisation_bp"] == 480 * 10_000 // 1440
    assert f1["alloy_sequence"] == ["GJL250", "GJS400"]
    assert f1["changeovers"] == 1
    assert report["idle_furnaces"] == ["F2"]
    assert [h["heat_code"] for h in report["unscheduled_planned_heats"]] == ["H-3"]


def test_window_must_be_positive(store: Store) -> None:
    with pytest.raises(ValidationError, match="after since"):
        melt_shop.melt_shop_report(store, UNTIL, SINCE)
