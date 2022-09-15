import pytest

from meltmark import energy, heats, molds, quote_decisions, quote_margin
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR
from test_quote_decisions import sent_quote


def test_quote_vs_actual_before_production(store: Store) -> None:
    sent_quote(store)
    with pytest.raises(ConflictError, match="margin needs an accepted"):
        quote_margin.quote_vs_actual(store, "Q-1")
    quote_decisions.accept_quotation(store, ACTOR, "Q-1", as_of="2027-01-10")
    report = quote_margin.quote_vs_actual(store, "Q-1")
    assert report["estimated_cost_cents"] > 0
    assert report["actual_cost_cents"] == 0
    assert report["revenue_cents"] == 545_000 + 9_000
    assert {line["revenue_basis"] for line in report["lines"]} == {"quoted"}


def test_actual_material_and_energy_land_on_the_order(store: Store) -> None:
    sent_quote(store)
    quote_decisions.accept_quotation(store, ACTOR, "Q-1", as_of="2027-01-10")
    # Mold for the accepted order, allocated to heat H-1 (800 kg at 55c/kg
    # from the shared seed), then melt and record energy.
    molds.create_mold(store, ACTOR, "M-9", "Q-1-1", gating_g=8_000, riser_g=6_000)
    molds.allocate_mold(store, ACTOR, "M-9", "H-1")
    heats.transition(store, ACTOR, "H-1", "melted")
    energy.record_energy(store, ACTOR, "heat", "H-1", 400_000, 10, at="2027-01-12T08:00:00+00:00")
    report = quote_margin.quote_vs_actual(store, "Q-1")
    first = report["lines"][0]
    # The whole heat charge (800000g * 55c/kg = 44000c) and its energy
    # (400 kWh * 10c = 4000c) belong to the only allocated order.
    assert first["actual_material_cents"] == 44_000
    assert first["actual_energy_cents"] == 4_000
    assert first["cost_variance_cents"] == 48_000 - first["estimated_cost_cents"]
