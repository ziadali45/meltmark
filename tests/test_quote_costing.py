import pytest

from meltmark import quotations, quote_costing
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR
from test_quotations import add_housing_line, draft_quote


def test_cost_build_up_exact_components(store: Store) -> None:
    draft_quote(store)
    add_housing_line(store)
    build = quote_costing.cost_build_up(store, "Q-1")
    line = build["lines"][0]
    # 1250 kg: material 1250*80, energy 562.5 kWh*12, labour 100*35*90.
    assert line["components_cents"] == {
        "material": 100_000,
        "energy": 6_750,
        "labour": 315_000,
        "overhead": 42_175,
    }
    assert line["cost_cents"] == 463_925
    assert sum(line["components_cents"].values()) == line["cost_cents"]
    assert line["price_cents"] == 545_000
    assert line["margin_cents"] == 56_075
    assert build["margin_cents"] == 56_075
    assert build["components_cents"]["labour"] == 315_000


def test_tooling_amortised_largest_remainder(store: Store) -> None:
    draft_quote(store)
    quotations.add_line(
        store, ACTOR, "Q-1", "PH-9", "GJL250", 3, 1_000, 100, tooling_charge_cents=100
    )
    line = quote_costing.cost_build_up(store, "Q-1")["lines"][0]
    # 100 cents over 3 units: 34 + 33 + 33, first unit carries the extra.
    assert line["tooling_per_unit_cents"] == 34
    assert line["tooling_last_unit_cents"] == 33


def test_build_up_needs_rate_card(store: Store) -> None:
    draft_quote(store)
    quotations.create_quotation(store, ACTOR, "Q-9", "ACME", "2027-01-31", 30)
    with pytest.raises(ConflictError, match="no rate card"):
        quote_costing.cost_build_up(store, "Q-9")
