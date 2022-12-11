import pytest

from meltmark import core_inventory, core_shop, molds
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def test_machine_and_recipe_lifecycle(store: Store) -> None:
    machine = core_shop.create_machine(
        store, ACTOR, "CM-1", "Cold box 1", "cold_box", capacity_per_hour=120
    )
    assert machine["status"] == "available"
    assert machine["cores_made"] == 0
    recipe = core_shop.create_recipe(
        store,
        ACTOR,
        "CR-1",
        "Resin core sand",
        "resin",
        180,
        moisture_bp=40,
        cure_temp_c=220,
        cure_minutes=3,
    )
    assert recipe["binder_per_kg_sand_g"] == 18
    assert core_shop.recipe_binder_g(recipe, 50_000) == 900
    assert core_shop.recipe_binder_g(recipe, 1_001) == 18
    with pytest.raises(ValidationError, match="binder share"):
        core_shop.create_recipe(store, ACTOR, "CR-2", "Too rich", "resin", 2_500)
    core_shop.set_machine_status(store, ACTOR, "CM-1", "maintenance")
    assert [row["code"] for row in core_shop.list_machines(store, "maintenance")] == ["CM-1"]
    with pytest.raises(ConflictError, match="already maintenance"):
        core_shop.set_machine_status(store, ACTOR, "CM-1", "maintenance")
    core_shop.retire_recipe(store, ACTOR, "CR-1")
    assert core_shop.list_recipes(store, "active") == []
    with pytest.raises(ConflictError, match="already retired"):
        core_shop.retire_recipe(store, ACTOR, "CR-1")


def _shop(store: Store) -> None:
    seed_foundry(store)
    core_shop.create_machine(store, ACTOR, "CM-1", "Cold box 1", "cold_box")
    core_shop.create_recipe(store, ACTOR, "CR-1", "Resin core sand", "resin", 180)


def test_production_yield_and_defect_reconciliation(store: Store) -> None:
    _shop(store)
    batch = core_shop.record_production(
        store,
        ACTOR,
        "CP-1",
        "PH-100",
        92,
        "2026-12-20",
        quantity_scrap=8,
        machine_code="CM-1",
        recipe_code="CR-1",
        core_box_code="CB-1",
        sand_g=40_000,
    )
    assert batch["quantity_total"] == 100
    assert batch["yield_bp"] == 9_200
    assert batch["machine_code"] == "CM-1"
    classified = core_inventory.record_defect(store, ACTOR, "CD-1", "CP-1", "broken", 5)
    assert classified["defect_quantity"] == 5
    with pytest.raises(ConflictError, match="does not fit"):
        core_inventory.record_defect(store, ACTOR, "CD-2", "CP-1", "soft", 4)
    core_inventory.record_defect(store, ACTOR, "CD-2", "CP-1", "soft", 3)
    report = core_inventory.defect_report(store, "PH-100")
    assert report["classified"] == 8
    assert report["unclassified_scrap"] == 0
    assert report["scrap_bp"] == 800
    assert [(row["reason"], row["share_bp"]) for row in report["by_reason"]] == [
        ("broken", 6_250),
        ("soft", 3_750),
    ]
    assert core_shop.get_machine(store, "CM-1")["cores_made"] == 92


def test_inventory_issues_and_assembly_checks(store: Store) -> None:
    _shop(store)
    core_shop.record_production(
        store, ACTOR, "CP-1", "PH-100", 40, "2026-12-20", machine_code="CM-1"
    )
    molds.create_mold(store, ACTOR, "M-1", "ORD-1")
    assert core_inventory.inventory_for_part(store, "PH-100")["on_hand"] == 40
    assert core_inventory.inventory_for_part(store, "NOPE")["on_hand"] == 0
    issued = core_inventory.issue_cores(store, ACTOR, "CI-1", "PH-100", "M-1", 16, "2026-12-21")
    assert issued["on_hand"] == 24
    assert issued["mold_code"] == "M-1"
    with pytest.raises(ConflictError, match="24 on hand"):
        core_inventory.issue_cores(store, ACTOR, "CI-2", "PH-100", "M-1", 25, "2026-12-21")
    check = core_inventory.assembly_check(
        store, ACTOR, "CAC-1", "M-1", 16, 15, "2026-12-21", part_number="PH-100"
    )
    assert check["verdict"] == "fail"
    assert check["variance"] == -1
    passed = core_inventory.assembly_check(store, ACTOR, "CAC-2", "M-1", 16, 16, "2026-12-21")
    assert passed["verdict"] == "pass"
    fails = core_inventory.list_assembly_checks(store, verdict="fail")
    assert [row["code"] for row in fails] == ["CAC-1"]
    inventory = core_inventory.core_inventory(store)
    assert inventory[0]["produced_good"] == 40
    assert inventory[0]["issued"] == 16


def test_production_refuses_unavailable_machine_and_retired_recipe(
    store: Store,
) -> None:
    _shop(store)
    core_shop.set_machine_status(store, ACTOR, "CM-1", "maintenance")
    with pytest.raises(ConflictError, match="is maintenance"):
        core_shop.record_production(
            store, ACTOR, "CP-1", "PH-100", 10, "2026-12-20", machine_code="CM-1"
        )
    core_shop.retire_recipe(store, ACTOR, "CR-1")
    with pytest.raises(ConflictError, match="recipe CR-1 is retired"):
        core_shop.record_production(
            store, ACTOR, "CP-1", "PH-100", 10, "2026-12-20", recipe_code="CR-1"
        )
    with pytest.raises(ValidationError, match="not a core box"):
        core_shop.record_production(
            store, ACTOR, "CP-1", "PH-100", 10, "2026-12-20", core_box_code="PAT-1"
        )
    with pytest.raises(ValidationError, match="at least one core"):
        core_shop.record_production(store, ACTOR, "CP-1", "PH-100", 0, "2026-12-20")
