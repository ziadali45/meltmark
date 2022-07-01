"""Shared foundry seed for production tests: one alloy, customer, pattern,
core box, furnace, confirmed order, and a charged heat. Seeding goes through
the domain creators so tests exercise the same rules as the CLI."""

from meltmark import alloys, customers, furnaces, heats, orders, tooling
from meltmark.store import Store

ACTOR = "sam"


def seed_foundry(store: Store, *, melt_heat: bool = False) -> None:
    alloys.create_alloy(store, ACTOR, "GJL250", "Grey iron 250", "iron", 1200, 1400)
    alloys.set_chemistry(store, ACTOR, "GJL250", "C", 320, 360, 340)
    customers.create_customer(store, ACTOR, "ACME", "Acme Castings", "ops@acme.example")
    tooling.create_tooling(
        store, ACTOR, "PAT-1", "pattern", "Housing pattern", alloy_code="GJL250", cavities=4
    )
    tooling.create_tooling(store, ACTOR, "CB-1", "core_box", "Housing core box", cavities=2)
    furnaces.create_furnace(store, ACTOR, "F1", "Induction 1", "induction", 1_000_000, 50)
    orders.create_order(
        store,
        ACTOR,
        "ORD-1",
        "ACME",
        "GJL250",
        "PH-100",
        40,
        12_500,
        4599,
        tooling_code="PAT-1",
    )
    orders.transition(store, ACTOR, "ORD-1", "confirmed")
    heats.create_heat(store, ACTOR, "H-1", "F1", "GJL250")
    heats.add_charge(store, ACTOR, "H-1", "pig_iron", "Pig iron", 800_000, 55)
    if melt_heat:
        heats.transition(store, ACTOR, "H-1", "melted")
