"""Charge mix composition report."""

from meltmark import charge_mix
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    assert charge_mix.charge_mix(store)["alloys"] == []


def test_seeded_charge(foundry: Store) -> None:
    alloys = charge_mix.charge_mix(foundry)["alloys"]
    assert len(alloys) == 1
    assert alloys[0]["alloy_code"] == "GJL250"
    assert alloys[0]["total_mass_g"] == 800_000
    assert alloys[0]["kinds"][0]["kind"] == "pig_iron"
    assert alloys[0]["kinds"][0]["share_bp"] == 10_000


def test_alloy_filter(foundry: Store) -> None:
    assert charge_mix.charge_mix(foundry, alloy_code="NOPE")["alloys"] == []
