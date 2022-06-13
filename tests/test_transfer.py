from meltmark import alloys, customers, furnaces, heats, orders, tooling, transfer
from meltmark.store import Store


def seed(store: Store) -> None:
    alloys.create_alloy(store, "sam", "GJL250", "Grey iron", "iron", 1200, 1400)
    alloys.set_chemistry(store, "sam", "GJL250", "C", 320, 360, 340)
    customers.create_customer(store, "sam", "ACME", "Acme", "ops@acme.example")
    tooling.create_tooling(store, "sam", "PAT-1", "pattern", "Housing", alloy_code="GJL250")
    furnaces.create_furnace(store, "sam", "F1", "Induction", "induction", 1_000_000, 50)
    orders.create_order(
        store,
        "sam",
        "ORD-1",
        "ACME",
        "GJL250",
        "PH-100",
        40,
        12_500,
        4599,
        tooling_code="PAT-1",
    )
    heats.create_heat(store, "sam", "H-1", "F1", "GJL250")
    heats.add_charge(store, "sam", "H-1", "pig_iron", "Pig", 800_000, 55)


def test_export_bundle_uses_codes(store: Store) -> None:
    seed(store)
    bundle = transfer.export_bundle(store)
    assert bundle["version"] == 1
    assert bundle["alloys"][0]["chemistry"] == [
        {"element": "C", "min_bp": 320, "max_bp": 360, "target_bp": 340}
    ]
    assert bundle["orders"][0]["customer_code"] == "ACME"
    assert bundle["orders"][0]["tooling_code"] == "PAT-1"
    assert bundle["heats"][0]["charge"][0]["mass_g"] == 800_000
    assert "id" not in bundle["alloys"][0]
