"""Melt treatments: fade windows judged at pour time."""

from pathlib import Path

from meltmark import melt_treatments
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _treat(store: Store) -> None:
    melt_treatments.record_treatment(
        store,
        ACTOR,
        "MT-1",
        "H-1",
        "inoculation",
        "FeSi75",
        2_500,
        "2027-02-01T08:00:00+00:00",
        20,
        ladle="L-2",
    )


def test_fade_check(foundry: Store) -> None:
    _treat(foundry)
    fresh = melt_treatments.fade_check(foundry, "H-1", "2027-02-01T08:15:00+00:00")
    assert fresh["faded_kinds"] == []
    assert fresh["treatments"][0]["minutes_remaining_at_pour"] == 5
    late = melt_treatments.fade_check(foundry, "H-1", "2027-02-01T08:30:00+00:00")
    assert late["faded_kinds"] == ["inoculation"]
    assert "degassing" in late["untreated_kinds"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _treat(foundry)
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        row = melt_treatments.get_treatment(fresh, "MT-1")
        assert row["heat_code"] == "H-1"
        assert row["fade_minutes"] == 20
    finally:
        fresh.close()
