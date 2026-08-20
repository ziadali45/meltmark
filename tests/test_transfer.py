import os
import stat
from pathlib import Path

import pytest

from meltmark import (
    alloys,
    backup,
    cores,
    energy,
    exporting,
    furnaces,
    heats,
    inspection_plans,
    inspections,
    maintenance,
    materials,
    molds,
    nonconformances,
    tooling,
    transfer,
    treatment,
)
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import seed_foundry, seed_lot


def seed(store: Store) -> None:
    seed_foundry(store)


def test_export_bundle_uses_codes(store: Store) -> None:
    seed(store)
    bundle = exporting.export_bundle(store)
    assert bundle["version"] == exporting.BUNDLE_VERSION == 9
    assert bundle["alloys"][0]["chemistry"] == [
        {"element": "C", "min_bp": 320, "max_bp": 360, "target_bp": 340}
    ]
    assert bundle["orders"][0]["customer_code"] == "ACME"
    assert bundle["orders"][0]["tooling_code"] == "PAT-1"
    assert bundle["heats"][0]["charge"][0]["mass_g"] == 800_000
    assert "id" not in bundle["alloys"][0]


def test_import_reference_data_with_partial_errors(store: Store, tmp_path: Path) -> None:
    seed(store)
    bundle = exporting.export_bundle(store)
    bundle = {k: bundle[k] for k in ("version", "alloys", "customers", "tooling", "furnaces")}
    bundle["alloys"].append({"code": "BAD", "name": "x", "family": "unobtainium"})
    bundle["customers"].append({"code": "ACME", "name": "duplicate"})
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, "sam", bundle)
        assert result["partial"] is True
        # Every section that landed a row, exactly; the long
        # table below then pins the named sections at zero
        # without going stale as new sections are added.
        landed = {name: n for name, n in result["imported"].items() if n}
        assert landed == {"alloys": 1, "customers": 1, "tooling": 2, "furnaces": 1}
        expected_zero = {
            "alloys": 1,
            "customers": 1,
            "tooling": 2,  # pattern and core box from the shared seed
            "furnaces": 1,
            "orders": 0,
            "heats": 0,
            "ladles": 0,
            "molds": 0,
            "cores": 0,
            "pours": 0,
            "lots": 0,
            "treatment_units": 0,
            "treatment_cycles": 0,
            "inspection_plans": 0,
            "inspections": 0,
            "nonconformances": 0,
            "material_lots": 0,
            "material_consumptions": 0,
            "material_adjustments": 0,
            "meter_readings": 0,
            "energy_entries": 0,
            "maintenance_plans": 0,
            "work_orders": 0,
            "relining_records": 0,
            "audit": 0,
            "rate_cards": 0,
            "suppliers": 0,
            "quotations": 0,
            "purchase_orders": 0,
            "goods_receipts": 0,
            "shipments": 0,
            "invoices": 0,
            "credit_notes": 0,
            "payments": 0,
            "schedule_entries": 0,
            "scrap_events": 0,
            "sand_batches": 0,
            "sand_tests": 0,
            "sand_events": 0,
            "mold_sand_consumption": 0,
            "spectrometer_readings": 0,
            "heat_decisions": 0,
            "correction_additions": 0,
            "employees": 0,
            "shifts": 0,
            "shift_rosters": 0,
            "labour_bookings": 0,
            "incidents": 0,
            "permits": 0,
            "emissions_readings": 0,
            "equipment_inspections": 0,
            "customer_returns": 0,
            "tooling_profiles": 0,
            "tooling_inspections": 0,
            "tooling_repairs": 0,
            "tooling_dimensions": 0,
            "tooling_usage": 0,
            "core_machines": 0,
            "core_recipes": 0,
            "core_production": 0,
            "core_issues": 0,
            "core_assembly_checks": 0,
            "refractory_materials": 0,
            "furnace_campaigns": 0,
            "refractory_consumption": 0,
            "lining_readings": 0,
            "power_readings": 0,
            "spc_series": 0,
            "count_sessions": 0,
            "inventory_adjustments": 0,
            "standard_costs": 0,
            "cost_rates": 0,
            "count_schedules": 0,
            "part_revisions": 0,
            "engineering_changes": 0,
            "change_impacts": 0,
            "warehouse_bins": 0,
            "finished_stock": 0,
            "stock_movements": 0,
            "dispatch_staging": 0,
            "instruments": 0,
            "calibrations": 0,
            "supplier_audits": 0,
            "supplier_approvals": 0,
            "supplier_corrective_actions": 0,
            "training_courses": 0,
            "training_records": 0,
            "competency_requirements": 0,
            "controlled_documents": 0,
            "document_approvals": 0,
            "document_links": 0,
            "document_usage": 0,
            "waste_records": 0,
            "utility_readings": 0,
            "environmental_targets": 0,
            "recall_drills": 0,
            "fmea_studies": 0,
            "fmea_items": 0,
            "control_plans": 0,
            "control_plan_lines": 0,
            "pack_specs": 0,
            "packed_units": 0,
            "label_checks": 0,
            "internal_audits": 0,
            "audit_findings": 0,
            "msa_studies": 0,
            "msa_readings": 0,
            "ppap_submissions": 0,
            "ppap_elements": 0,
            "customer_complaints": 0,
            "lpa_checks": 0,
            "lpa_items": 0,
            "apqp_programmes": 0,
            "apqp_deliverables": 0,
            "apqp_gates": 0,
            "apqp_milestones": 0,
            "launch_readiness_items": 0,
            "quality_cost_entries": 0,
            "quality_cost_targets": 0,
            "energy_budgets": 0,
            "energy_reviews": 0,
            "energy_review_actions": 0,
            "supplier_development_plans": 0,
            "supplier_visits": 0,
            "supplier_improvement_projects": 0,
            "supplier_phase_outs": 0,
            "charge_profiles": 0,
            "charge_profile_lines": 0,
            "mrp_runs": 0,
            "mrp_requirements": 0,
            "capacity_resources": 0,
            "part_routings": 0,
            "capacity_scenarios": 0,
            "capacity_demands": 0,
            "capacity_evaluations": 0,
            "customer_scorecards": 0,
            "scorecard_metrics": 0,
            "scorecard_actions": 0,
            "warranty_claims": 0,
            "containment_plans": 0,
            "containment_inspections": 0,
            "shift_records": 0,
            "downtime_events": 0,
            "lpa_schedules": 0,
            "lpa_questions": 0,
            "lpa_completions": 0,
            "ht_qualifications": 0,
            "ht_surveys": 0,
            "lining_campaigns": 0,
            "lining_wear_checks": 0,
            "lining_patches": 0,
            "validation_protocols": 0,
            "validation_criteria": 0,
            "validation_runs": 0,
            "validation_measurements": 0,
            "shift_handovers": 0,
            "handover_items": 0,
            "emission_factors": 0,
            "carbon_targets": 0,
        }
        assert all(
            result["imported"][name] == 0 for name, count in expected_zero.items() if count == 0
        )
        assert [(e["section"], e["index"]) for e in result["errors"]] == [
            ("alloys", 1),
            ("customers", 1),
        ]
        assert alloys.get_alloy(fresh, "GJL250")["chemistry"][0]["element"] == "C"
        assert tooling.get_tooling(fresh, "PAT-1")["alloy_code"] == "GJL250"
    finally:
        fresh.close()


def test_import_rejects_bad_bundle_shape(store: Store) -> None:
    with pytest.raises(ValidationError, match="version"):
        transfer.import_bundle(store, "sam", {"version": 99})
    with pytest.raises(ValidationError, match="unknown sections"):
        transfer.import_bundle(store, "sam", {"version": 1, "widgets": []})
    # Version 1 and 2 bundles still import; sections they lack import as empty.
    legacy = transfer.import_bundle(store, "sam", {"version": 1, "customers": []})
    assert legacy["errors"] == []
    previous = transfer.import_bundle(store, "sam", {"version": 2, "customers": []})
    assert previous["errors"] == []
    result = transfer.import_bundle(
        store, "sam", {"version": 1, "alloys": [{"code": "X", "surprise": 1}]}
    )
    assert result["partial"] is True
    assert "unknown fields" in result["errors"][0]["error"]


def test_full_round_trip(store: Store, tmp_path: Path) -> None:
    seed(store)  # order arrives confirmed from the shared seed
    heats.transition(store, "sam", "H-1", "melted")
    heats.record_outcome(store, "sam", "H-1", 780_000, 624_000, 120_000)
    bundle = exporting.export_bundle(store)
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, "sam", bundle)
        assert result["errors"] == []
        assert result["imported"]["orders"] == 1
        assert result["imported"]["heats"] == 1
        exported = exporting.export_bundle(fresh)
        # Every section round-trips exactly; audit is append-only, so the
        # imported trail is present plus the import's own audit entries.
        assert {k: v for k, v in exported.items() if k != "audit"} == {
            k: v for k, v in bundle.items() if k != "audit"
        }
        for entry in bundle["audit"]:
            assert entry in exported["audit"]
        assert len(exported["audit"]) > len(bundle["audit"])
        # Lining wear recorded once, not once per import step.
        assert furnaces.get_furnace(fresh, "F1")["lining_heats"] == 1
    finally:
        fresh.close()


def test_backup_and_restore(store: Store, tmp_path: Path) -> None:
    seed(store)
    backup_path = tmp_path / "backup.db"
    result = backup.backup(store, backup_path)
    assert result["bytes"] > 0
    assert stat.S_IMODE(os.stat(backup_path).st_mode) == 0o600
    with pytest.raises(ValidationError, match="already exists"):
        backup.backup(store, backup_path)
    restored = tmp_path / "restored.db"
    out = backup.restore(backup_path, restored)
    assert out["alloys"] == 1
    check = Store(restored)
    try:
        assert alloys.get_alloy(check, "GJL250")["name"] == "Grey iron 250"
    finally:
        check.close()
    with pytest.raises(ValidationError, match="does not exist"):
        backup.restore(tmp_path / "nope.db", tmp_path / "x.db")


def test_bundle_v2_production_round_trip(store: Store, tmp_path: Path) -> None:
    seed_lot(store)  # order, heat, ladle, pour, mold, lot with route steps
    molds.create_mold(store, "sam", "M-2", "ORD-1")
    cores.create_cores(
        store, "sam", "CORE-1", "M-2", 4, 40_000, 2_000, "resin", core_box_code="CB-1"
    )
    materials.create_lot(
        store,
        "sam",
        "SCR-1",
        "scrap",
        "Yard",
        500_000,
        cost_cents_per_kg=40,
        chemistry_bp={"C": 300},
    )
    heats.create_heat(store, "sam", "H-2", "F1", "GJL250")
    materials.charge_from_stock(store, "sam", "H-2", 100_000, kind="scrap")
    materials.adjust_lot(store, "sam", "SCR-1", -1_000, "stocktake")
    energy.record_meter(store, "sam", "furnace", "F1", 1_000_000, at="2026-12-25T08:00:00+00:00")
    energy.record_energy(store, "sam", "heat", "H-1", 400_000, 10, at="2026-12-25T12:00:00+00:00")
    treatment.create_unit(store, "sam", "OVEN-1", "Oven 1", "oven", 2_000_000)
    treatment.schedule_cycle(
        store,
        "sam",
        "TC-1",
        "OVEN-1",
        "LOT-1",
        "normalizing",
        "2026-12-26T08:00:00+00:00",
        "2026-12-26T12:00:00+00:00",
        900,
        120,
        50_000,
    )
    inspection_plans.create_plan(store, "sam", "IP-1", "PH-100", "GJL250")
    inspection_plans.add_check(store, "sam", "IP-1", "bore", "dimensional", 49_900, 50_100, 50_000)
    inspections.open_inspection(store, "sam", "INSP-1", "LOT-1", "IP-1")
    inspections.record_result(store, "sam", "INSP-1", "bore", measured_value=50_250)
    nonconformances.raise_ncr(
        store,
        "sam",
        "NCR-1",
        "LOT-1",
        "dimensional",
        "major",
        "bore oversize",
        inspection_code="INSP-1",
    )
    maintenance.create_plan(
        store,
        "sam",
        "PM-FURNACE-WEEKLY",
        "furnace",
        "F1",
        "Inspect lining and coils",
        interval_days=7,
        at="2026-11-15T06:30:00+00:00",
    )
    maintenance.create_work_order(store, "sam", "WO-1", "ladle", "L-1", "preventive", "Ladle check")
    bundle = exporting.export_bundle(store)
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, "sam", bundle)
        assert result["errors"] == []
        for section in (
            "ladles",
            "molds",
            "cores",
            "pours",
            "lots",
            "treatment_cycles",
            "inspections",
            "nonconformances",
            "material_lots",
            "material_consumptions",
            "energy_entries",
            "maintenance_plans",
            "work_orders",
        ):
            assert result["imported"][section] >= 1, section
        exported = exporting.export_bundle(fresh)
        assert {k: v for k, v in exported.items() if k != "audit"} == {
            k: v for k, v in bundle.items() if k != "audit"
        }
        assert materials.get_lot(fresh, "SCR-1")["remaining_g"] == 399_000
    finally:
        fresh.close()


def test_bundle_v6_imports_without_launch_sections(store: Store, tmp_path: Path) -> None:
    bundle = exporting.export_bundle(store)
    assert bundle["version"] == exporting.BUNDLE_VERSION == 9
    launch_sections = (
        "apqp_programmes",
        "quality_cost_entries",
        "energy_budgets",
        "supplier_development_plans",
        "charge_profiles",
        "capacity_scenarios",
        "customer_scorecards",
        "warranty_claims",
        "containment_plans",
        "shift_records",
        "lpa_schedules",
        "ht_qualifications",
        "lining_campaigns",
        "validation_protocols",
        "shift_handovers",
        "emission_factors",
    )
    for section in launch_sections:
        bundle.pop(section, None)
    bundle["version"] = 6
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, "sam", bundle)
        assert result["errors"] == []
        for section in launch_sections:
            assert result["imported"][section] == 0, section
    finally:
        fresh.close()
