"""Alloy mix report."""

from meltmark import alloy_mix, alloys
from meltmark.store import Store
from seed import ACTOR


def test_mix_names_never_poured(foundry: Store) -> None:
    alloys.create_alloy(foundry, ACTOR, "EN-GJS-400", "Ductile iron", "iron")
    report = alloy_mix.alloy_mix(foundry)
    assert "EN-GJS-400" in report["never_poured"]
    assert report["families"]["iron"]["heats"] >= 1
