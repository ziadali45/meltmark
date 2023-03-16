import pytest

from meltmark import core_forecast, core_inventory, core_shop, molds
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _shop(store: Store) -> None:
    seed_foundry(store)
    core_shop.create_machine(store, ACTOR, "CM-1", "Cold box 1", "cold_box")
    core_shop.create_recipe(store, ACTOR, "CR-1", "Resin core sand", "resin", 180)
    batch = {"quantity_scrap": 8, "machine_code": "CM-1", "recipe_code": "CR-1"}
    core_shop.record_production(store, ACTOR, "CP-1", "PH-100", 92, "2026-12-20", **batch)
    molds.create_mold(store, ACTOR, "M-1", "ORD-1")
    core_inventory.issue_cores(store, ACTOR, "CI-1", "PH-100", "M-1", 16, "2026-12-21")


def test_stock_cover_at_issue_rate(store: Store) -> None:
    _shop(store)
    result = core_forecast.stock_cover(store, "2026-12-31", warn_days=60)
    assert result["low_cover_count"] == 1
    part = result["parts"][0]
    assert part["part_number"] == "PH-100"
    assert part["on_hand"] == 76
    assert part["span_days"] == 10
    assert part["issued_per_day_milli"] == 1_600
    assert part["cover_days"] == 47
    assert part["run_out_on"] == "2027-02-16"
    assert part["low_cover"] is True
    relaxed = core_forecast.stock_cover(store, "2026-12-31", warn_days=7)
    assert relaxed["parts"][0]["low_cover"] is False
    assert relaxed["low_cover_count"] == 0
    with pytest.raises(ValidationError, match="warn days"):
        core_forecast.stock_cover(store, "2026-12-31", warn_days=-1)


def test_stock_cover_without_issues_rates_nothing(store: Store) -> None:
    seed_foundry(store)
    core_shop.record_production(store, ACTOR, "CP-9", "PH-200", 10, "2026-12-20")
    result = core_forecast.stock_cover(store, "2026-12-31")
    part = result["parts"][0]
    assert part["cover_days"] is None
    assert part["run_out_on"] is None
    assert part["cover_note"] == "never issued; no rate"
    assert part["low_cover"] is False


def test_yield_by_machine_and_recipe(store: Store) -> None:
    _shop(store)
    by_machine = core_forecast.yield_by(store, "machine")
    assert by_machine["dimension"] == "machine"
    group = by_machine["groups"][0]
    assert group["grp"] == "CM-1"
    assert group["good"] == 92
    assert group["scrap"] == 8
    assert group["batches"] == 1
    assert group["yield_bp"] == 9_200
    by_recipe = core_forecast.yield_by(store, "recipe")
    assert by_recipe["groups"][0]["grp"] == "CR-1"
    assert by_recipe["groups"][0]["yield_bp"] == 9_200
    with pytest.raises(ValidationError, match="dimension"):
        core_forecast.yield_by(store, "operator")


def test_assembly_pass_rate_by_part(store: Store) -> None:
    _shop(store)
    core_inventory.assembly_check(
        store, ACTOR, "CAC-1", "M-1", 16, 15, "2026-12-21", part_number="PH-100"
    )
    core_inventory.assembly_check(
        store, ACTOR, "CAC-2", "M-1", 16, 16, "2026-12-21", part_number="PH-100"
    )
    result = core_forecast.assembly_pass_rate(store)
    assert result["checks"] == 2
    assert result["passed"] == 1
    assert result["pass_bp"] == 5_000
    assert result["by_part"][0]["part_number"] == "PH-100"
    assert result["by_part"][0]["pass_bp"] == 5_000
