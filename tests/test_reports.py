from meltmark import alloys, customers, furnaces, heats, orders, reports
from meltmark.store import Store


def test_summary_aggregates(store: Store) -> None:
    alloys.create_alloy(store, "sam", "GJL250", "Grey iron", "iron")
    customers.create_customer(store, "sam", "ACME", "Acme")
    furnaces.create_furnace(store, "sam", "F1", "Induction", "induction", 1_000_000, 50)
    orders.create_order(store, "sam", "ORD-1", "ACME", "GJL250", "PH-100", 40, 12_500, 4599)
    orders.create_order(store, "sam", "ORD-2", "ACME", "GJL250", "PH-200", 10, 5_000, 1000)
    orders.transition(store, "sam", "ORD-1", "confirmed")
    heats.create_heat(store, "sam", "H-1", "F1", "GJL250")
    heats.add_charge(store, "sam", "H-1", "pig_iron", "Pig", 800_000, 55)
    heats.transition(store, "sam", "H-1", "melted")
    heats.record_outcome(store, "sam", "H-1", 780_000, 624_000, 120_000)

    summary = reports.summary(store)
    assert summary["counts"] == {
        "alloys": 1,
        "customers": 1,
        "tooling": 0,
        "furnaces": 1,
        "orders": 2,
        "heats": 1,
    }
    # Only the confirmed order counts as open value.
    assert summary["open_order_value_cents"] == 40 * 4599
    by_status = {r["status"]: r for r in summary["orders_by_status"]}
    assert by_status["draft"]["value_cents"] == 10_000
    assert by_status["confirmed"]["casting_g"] == 500_000
    assert summary["yield_by_alloy"] == [
        {
            "alloy_code": "GJL250",
            "poured_heats": 1,
            "charge_g": 800_000,
            "good_g": 624_000,
            "returns_g": 120_000,
            "yield_bp": 7_800,
            "loss_g": 56_000,
        }
    ]
    assert summary["furnaces"][0]["heats"] == 1
    assert summary["furnaces"][0]["lining_heats"] == 1
