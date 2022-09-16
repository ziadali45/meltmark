from meltmark import energy, route, scrap_costs
from meltmark.store import Store
from seed import ACTOR, seed_lot
from test_rate_cards import make_card


def test_scrap_cost_by_reason_alloy_period(store: Store) -> None:
    seed_lot(store)
    make_card(store)
    energy.record_energy(store, ACTOR, "heat", "H-1", 400_000, 10, "2026-12-26T10:00:00+00:00")
    route.start_step(store, ACTOR, "LOT-1", "cut_off")
    route.complete_step(store, ACTOR, "LOT-1", "cut_off", duration_minutes=60)
    route.scrap_from_lot(store, ACTOR, "LOT-1", 1, "porosity")
    report = scrap_costs.scrap_cost_report(store, "RC-1")
    (row,) = report["rows"]
    assert row["bucket"] == "porosity"
    assert row["castings"] == 1
    assert row["scrap_g"] == 12_500
    assert row["material_cents"] == 687  # 12.5 kg at 55c/kg, floored
    assert row["energy_cents"] == 62
    assert row["absorbed_minutes"] == 15  # 60 lot minutes, one of four castings
    assert row["labour_cents"] == 1_350
    assert report["total_cents"] == 687 + 62 + 1_350
    by_alloy = scrap_costs.scrap_cost_report(store, "RC-1", group_by="alloy")
    assert by_alloy["rows"][0]["bucket"] == "GJL250"
    by_period = scrap_costs.scrap_cost_report(store, "RC-1", group_by="period")
    assert len(by_period["rows"][0]["bucket"]) == 7


def test_rework_and_first_pass_yield(store: Store) -> None:
    seed_lot(store)
    make_card(store)
    for step in ("cut_off", "grinding", "heat_treatment", "machining"):
        route.start_step(store, ACTOR, "LOT-1", step)
        route.complete_step(store, ACTOR, "LOT-1", step, duration_minutes=30)
    route.rework_lot(store, ACTOR, "LOT-1", "grinding", "surface")
    route.start_step(store, ACTOR, "LOT-1", "grinding")
    route.complete_step(store, ACTOR, "LOT-1", "grinding", duration_minutes=45)
    report = scrap_costs.rework_report(store, "RC-1")
    grinding = next(r for r in report["rows"] if r["step"] == "grinding")
    assert grinding["minutes"] == 45
    assert grinding["labour_cents"] == 45 * 90
    assert report["attempts"] >= 1
    for step in ("heat_treatment", "machining", "coating"):
        route.start_step(store, ACTOR, "LOT-1", step)
        route.complete_step(store, ACTOR, "LOT-1", step, duration_minutes=10)
    yield_report = scrap_costs.first_pass_yield(store)
    (period,) = yield_report["periods"]
    assert period["lots"] == 1
    assert period["first_pass"] == 0  # reworked, so not first pass
    assert period["first_pass_bp"] == 0
