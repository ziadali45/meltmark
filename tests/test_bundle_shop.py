from pathlib import Path

from meltmark import (
    campaign_life,
    campaigns,
    core_inventory,
    core_shop,
    count_adjust,
    cycle_counts,
    exporting,
    materials,
    molds,
    pattern_dimensions,
    pattern_shop,
    spc,
    spc_stats,
    standard_costs,
    tooling_life,
    transfer,
)
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _seed_shop(store: Store) -> None:
    seed_foundry(store)
    pattern_shop.set_profile(
        store,
        ACTOR,
        "PAT-1",
        storage_location="Rack A3",
        purchase_cost_cents=40_000,
        expected_castings=4_000,
    )
    pattern_shop.record_inspection(store, ACTOR, "TI-1", "PAT-1", "visual", "pass", "2026-12-01")
    pattern_dimensions.define_dimension(store, ACTOR, "PAT-1", "bore", 50_000, 100)
    pattern_dimensions.record_dimension_reading(
        store, ACTOR, "TDR-1", "PAT-1", "bore", 50_040, "2026-12-02"
    )
    tooling_life.record_usage(store, ACTOR, "TU-1", "PAT-1", 120, "2026-12-03")
    core_shop.create_machine(store, ACTOR, "CM-1", "Cold box 1", "cold_box")
    core_shop.create_recipe(store, ACTOR, "CRCP-1", "Phenolic resin", "resin", 180)
    core_shop.record_production(
        store,
        ACTOR,
        "CP-1",
        "PH-100",
        40,
        "2026-12-04",
        machine_code="CM-1",
        recipe_code="CRCP-1",
        quantity_scrap=2,
    )
    core_inventory.record_defect(store, ACTOR, "CD-1", "CP-1", "broken", 2)
    molds.create_mold(store, ACTOR, "M-1", "ORD-1")
    core_inventory.issue_cores(store, ACTOR, "CI-1", "PH-100", "M-1", 4, "2026-12-05")
    core_inventory.assembly_check(store, ACTOR, "CAC-1", "M-1", 4, 4, "2026-12-05")
    campaigns.create_refractory(
        store, ACTOR, "REF-1", "Alumina castable", "castable", cost_cents_per_kg=320
    )
    campaigns.start_campaign(store, ACTOR, "FC-1", "F1", "2026-12-01", heat_limit=50)
    campaign_life.record_consumption(
        store, ACTOR, "RC-1", "FC-1", "REF-1", "reline", 250_000, "2026-12-01"
    )
    campaign_life.record_lining_reading(store, ACTOR, "LR-1", "FC-1", "sidewall", 900, "2026-12-01")
    campaign_life.record_power_reading(
        store,
        ACTOR,
        "PR-1",
        "F1",
        "coil",
        "2026-12-02T08:00:00+00:00",
        heat_code="H-1",
        voltage_v=575,
    )
    spc.create_series(
        store,
        ACTOR,
        "SPC-C",
        "Carbon",
        "chemistry",
        unit="ppm",
        alloy_code="GJL250",
        lsl_milli=3_200_000,
        usl_milli=3_600_000,
    )
    spc_stats.record_point(store, ACTOR, "SP-1", "SPC-C", 3_400_000, "2026-12-02T08:00:00+00:00")
    materials.create_lot(store, ACTOR, "ML-1", "pig_iron", "Supplier", 500_000)
    cycle_counts.create_session(store, ACTOR, "CC-1", "material", "2026-12-06")
    count_adjust.record_count(store, "lee", "CC-1", "ML-1", 499_000)
    count_adjust.investigate(store, "lee", "CC-1", "ML-1", "spillage")
    count_adjust.adjust_line(store, ACTOR, "CC-1", "ML-1", "pat")
    count_adjust.close_session(store, ACTOR, "CC-1")
    standard_costs.create_standard_cost(
        store, ACTOR, "SC-1", "PH-100", material_cents=2_000, overhead_bp=1_000
    )
    standard_costs.set_cost_rates(store, ACTOR, "CR-1", lab_reading_cents=2_500, overhead_bp=900)


def test_shop_sections_round_trip(store: Store, tmp_path: Path) -> None:
    _seed_shop(store)
    bundle = exporting.export_bundle(store)
    assert bundle["version"] == exporting.BUNDLE_VERSION == 9
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, ACTOR, bundle)
        assert result["errors"] == []
        shop_sections = (
            "tooling_profiles",
            "tooling_inspections",
            "tooling_dimensions",
            "tooling_usage",
            "core_machines",
            "core_recipes",
            "core_production",
            "core_issues",
            "core_assembly_checks",
            "refractory_materials",
            "furnace_campaigns",
            "refractory_consumption",
            "lining_readings",
            "power_readings",
            "spc_series",
            "count_sessions",
            "standard_costs",
            "cost_rates",
        )
        for section in shop_sections:
            assert result["imported"][section] >= 1, section
        exported = exporting.export_bundle(fresh)
        assert {k: v for k, v in exported.items() if k != "audit"} == {
            k: v for k, v in bundle.items() if k != "audit"
        }
        assert exported["tooling_profiles"][0]["storage_location"] == "Rack A3"
        assert exported["core_production"][0]["defects"][0]["reason"] == "broken"
        assert exported["spc_series"][0]["points"][0]["value_milli"] == 3_400_000
        assert exported["count_sessions"][0]["lines"][0]["status"] == "adjusted"
        audit_before = len(exported["audit"])
        again = transfer.import_bundle(fresh, ACTOR, {"version": 4, "audit": []})
        assert again["errors"] == []
        assert len(exporting.export_bundle(fresh)["audit"]) >= audit_before
    finally:
        fresh.close()
