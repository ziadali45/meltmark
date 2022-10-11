from meltmark import due_risk, orders
from meltmark.store import Store
from seed import ACTOR, seed_lot


def test_risk_buckets_from_remaining_steps(store: Store) -> None:
    seed_lot(store)  # ORD-1 confirmed, LOT-1 with 5 route steps left
    store.conn.execute("UPDATE orders SET due_date = '2026-12-30' WHERE code = 'ORD-1'")
    report = due_risk.due_date_risk(store, as_of="2026-12-27", steps_per_day=1)
    (row,) = report["orders"]
    assert row["remaining_steps"] == 5
    assert row["projected_finish"] == "2027-01-01"
    assert row["risk"] == "at_risk"
    assert report["at_risk"] == 1
    faster = due_risk.due_date_risk(store, as_of="2026-12-27", steps_per_day=2)
    assert faster["orders"][0]["projected_finish"] == "2026-12-30"
    assert faster["orders"][0]["risk"] == "on_track"
    overdue = due_risk.due_date_risk(store, as_of="2027-01-05")
    assert overdue["orders"][0]["risk"] == "overdue"
    assert overdue["overdue"] == 1


def test_uncast_order_projects_melt_lead_plus_route(store: Store) -> None:
    seed_lot(store)
    orders.create_order(
        store, ACTOR, "ORD-2", "ACME", "GJL250", "PH-200", 5, 1_000, 500, due_date="2027-03-01"
    )
    orders.transition(store, ACTOR, "ORD-2", "confirmed")
    report = due_risk.due_date_risk(store, as_of="2027-01-01", steps_per_day=2, melt_lead_days=3)
    row = next(r for r in report["orders"] if r["order_code"] == "ORD-2")
    assert row["remaining_steps"] == 6
    assert row["projected_finish"] == "2027-01-07"  # 3 lead + 3 route days
    assert row["risk"] == "on_track"
