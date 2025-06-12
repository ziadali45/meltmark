"""JSON export sections for the growth modules. Bundles use business
codes, never row ids, so a bundle can move between databases."""

from typing import Any

from meltmark.store import Store


def ndt_sections(store: Store) -> dict[str, Any]:
    return {
        "ndt_examinations": store.rows(
            "SELECT e.code, l.code AS lot_code, e.part_number, e.method, e.standard, "
            "e.inspector, e.examined_on, e.quantity, e.status, e.result, "
            "e.completed_on, e.notes, e.actor, e.created_at "
            "FROM ndt_examinations e LEFT JOIN lots l ON l.id = e.lot_id ORDER BY e.code"
        ),
        "ndt_indications": store.rows(
            "SELECT i.code, e.code AS examination_code, i.kind, i.size_milli_mm, "
            "i.location, i.disposition, i.actor, i.created_at "
            "FROM ndt_indications i JOIN ndt_examinations e ON e.id = i.examination_id "
            "ORDER BY i.code"
        ),
    }


def mechanical_sections(store: Store) -> dict[str, Any]:
    return {
        "mech_test_batches": store.rows(
            "SELECT b.code, h.code AS heat_code, b.part_number, b.alloy_code, "
            "b.standard, b.lab, b.tested_on, b.status, b.result, b.completed_on, "
            "b.notes, b.actor, b.created_at FROM mech_test_batches b "
            "LEFT JOIN heats h ON h.id = b.heat_id ORDER BY b.code"
        ),
        "mech_specimens": store.rows(
            "SELECT s.code, b.code AS batch_code, s.kind, s.source, s.tensile_mpa, "
            "s.yield_mpa, s.elongation_bp, s.hardness_hb, s.impact_j, "
            "s.min_tensile_mpa, s.min_yield_mpa, s.min_elongation_bp, s.verdict, "
            "s.actor, s.created_at FROM mech_specimens s "
            "JOIN mech_test_batches b ON b.id = s.batch_id ORDER BY s.code"
        ),
    }


def microstructure_sections(store: Store) -> dict[str, Any]:
    return {
        "micro_samples": store.rows(
            "SELECT s.code, h.code AS heat_code, s.part_number, s.alloy_code, "
            "s.location, s.etchant, s.prepared_on, s.target_nodularity_bp, "
            "s.ferrite_min_bp, s.ferrite_max_bp, s.status, s.verdict, s.rated_on, "
            "s.notes, s.actor, s.created_at FROM micro_samples s "
            "LEFT JOIN heats h ON h.id = s.heat_id ORDER BY s.code"
        ),
        "micro_fields": store.rows(
            "SELECT f.code, s.code AS sample_code, f.magnification, f.graphite_form, "
            "f.graphite_size, f.nodularity_bp, f.ferrite_bp, f.pearlite_bp, "
            "f.actor, f.created_at FROM micro_fields f "
            "JOIN micro_samples s ON s.id = f.sample_id ORDER BY f.code"
        ),
    }


def gating_sections(store: Store) -> dict[str, Any]:
    return {
        "gating_designs": store.rows(
            "SELECT code, part_number, revision, system, sprue_area_mm2, "
            "runner_area_mm2, ingate_area_mm2, casting_g, gating_g, pour_time_s, "
            "status, approved_by, approved_on, notes, actor, created_at "
            "FROM gating_designs ORDER BY code"
        ),
        "gating_trials": store.rows(
            "SELECT t.code, d.code AS design_code, h.code AS heat_code, t.poured_on, "
            "t.molds_poured, t.molds_good, t.misruns, t.verdict, t.actor, t.created_at "
            "FROM gating_trials t JOIN gating_designs d ON d.id = t.design_id "
            "LEFT JOIN heats h ON h.id = t.heat_id ORDER BY t.code"
        ),
    }


def thermal_sections(store: Store) -> dict[str, Any]:
    return {
        "curve_samples": store.rows(
            "SELECT s.code, h.code AS heat_code, s.alloy_code, s.cup_kind, "
            "s.sampled_on, s.liquidus_min_c, s.liquidus_max_c, s.status, s.verdict, "
            "s.liquidus_c, s.notes, s.actor, s.created_at FROM curve_samples s "
            "LEFT JOIN heats h ON h.id = s.heat_id ORDER BY s.code"
        ),
        "curve_points": store.rows(
            "SELECT p.code, s.code AS sample_code, p.elapsed_s, p.temp_c, "
            "p.actor, p.created_at FROM curve_points p "
            "JOIN curve_samples s ON s.id = p.sample_id ORDER BY p.code"
        ),
    }


def declaration_sections(store: Store) -> dict[str, Any]:
    return {
        "material_declarations": store.rows(
            "SELECT code, part_number, customer_code, part_weight_g, status, "
            "submitted_on, decided_on, decision_reason, notes, actor, created_at "
            "FROM material_declarations ORDER BY code"
        ),
        "declared_substances": store.rows(
            "SELECT s.code, d.code AS declaration_code, s.name, s.cas_number, "
            "s.category, s.mass_g, s.actor, s.created_at FROM declared_substances s "
            "JOIN material_declarations d ON d.id = s.declaration_id ORDER BY s.code"
        ),
    }


def lifting_sections(store: Store) -> dict[str, Any]:
    return {
        "lifting_equipment": store.rows(
            "SELECT code, kind, description, rated_kg, interval_days, status, "
            "next_due_on, notes, actor, created_at FROM lifting_equipment ORDER BY code"
        ),
        "lifting_inspections": store.rows(
            "SELECT i.code, e.code AS equipment_code, i.inspected_on, i.inspector, "
            "i.result, i.defects, i.actor, i.created_at FROM lifting_inspections i "
            "JOIN lifting_equipment e ON e.id = i.equipment_id ORDER BY i.code"
        ),
    }


def vibration_sections(store: Store) -> dict[str, Any]:
    return {
        "vibration_surveys": store.rows(
            "SELECT code, machine_code, surveyed_on, zone_b_milli, zone_c_milli, "
            "zone_d_milli, status, worst_zone, notes, actor, created_at "
            "FROM vibration_surveys ORDER BY code"
        ),
        "vibration_readings": store.rows(
            "SELECT r.code, s.code AS survey_code, r.point, r.axis, "
            "r.velocity_milli, r.zone, r.actor, r.created_at "
            "FROM vibration_readings r JOIN vibration_surveys s ON s.id = r.survey_id "
            "ORDER BY r.code"
        ),
    }


def oil_sections(store: Store) -> dict[str, Any]:
    return {
        "oil_samples": store.rows(
            "SELECT code, machine_code, sampled_on, viscosity_milli, "
            "viscosity_min_milli, viscosity_max_milli, water_ppm, max_water_ppm, "
            "metal_limit_ppm, status, verdict, notes, actor, created_at "
            "FROM oil_samples ORDER BY code"
        ),
        "oil_metals": store.rows(
            "SELECT m.code, s.code AS sample_code, m.metal, m.ppm, m.actor, "
            "m.created_at FROM oil_metals m JOIN oil_samples s ON s.id = m.sample_id "
            "ORDER BY m.code"
        ),
    }


def kaizen_sections(store: Store) -> dict[str, Any]:
    return {
        "kaizen_suggestions": store.rows(
            "SELECT code, title, area, category, proposer, submitted_on, "
            "annual_saving_cents, status, decided_on, decision_reason, "
            "implemented_on, notes, actor, created_at "
            "FROM kaizen_suggestions ORDER BY code"
        ),
        "kaizen_actions": store.rows(
            "SELECT a.code, s.code AS suggestion_code, a.description, a.owner, "
            "a.due_on, a.done_on, a.actor, a.created_at FROM kaizen_actions a "
            "JOIN kaizen_suggestions s ON s.id = a.suggestion_id ORDER BY a.code"
        ),
    }


def five_s_sections(store: Store) -> dict[str, Any]:
    return {
        "five_s_audits": store.rows(
            "SELECT code, area, audited_on, auditor, target_bp, status, "
            "total_score, notes, actor, created_at FROM five_s_audits ORDER BY code"
        ),
        "five_s_scores": store.rows(
            "SELECT s.code, a.code AS audit_code, s.pillar, s.score, s.findings, "
            "s.actor, s.created_at FROM five_s_scores s "
            "JOIN five_s_audits a ON a.id = s.audit_id ORDER BY s.code"
        ),
    }


def silica_sections(store: Store) -> dict[str, Any]:
    return {
        "silica_samples": store.rows(
            "SELECT code, area, task, worker, sampled_on, shift_minutes, "
            "limit_ug_m3, status, twa_ug_m3, verdict, notes, actor, created_at "
            "FROM silica_samples ORDER BY code"
        ),
        "silica_readings": store.rows(
            "SELECT r.code, s.code AS sample_code, r.period_minutes, "
            "r.concentration_ug_m3, r.location, r.actor, r.created_at "
            "FROM silica_readings r JOIN silica_samples s ON s.id = r.sample_id "
            "ORDER BY r.code"
        ),
    }


def noise_sections(store: Store) -> dict[str, Any]:
    return {
        "noise_surveys": store.rows(
            "SELECT code, area, task, worker, surveyed_on, shift_minutes, "
            "criterion_db, exchange_db, status, dose_bp, twa_db_milli, verdict, "
            "notes, actor, created_at FROM noise_surveys ORDER BY code"
        ),
        "noise_readings": store.rows(
            "SELECT r.code, s.code AS survey_code, r.period_minutes, r.level_db, "
            "r.location, r.actor, r.created_at FROM noise_readings r "
            "JOIN noise_surveys s ON s.id = r.survey_id ORDER BY r.code"
        ),
    }


def heat_stress_sections(store: Store) -> dict[str, Any]:
    return {
        "heat_stress_surveys": store.rows(
            "SELECT code, area, category, worker, surveyed_on, shift_minutes, "
            "acclimatised, limit_wbgt_milli, status, avg_wbgt_milli, verdict, "
            "notes, actor, created_at FROM heat_stress_surveys ORDER BY code"
        ),
        "heat_stress_readings": store.rows(
            "SELECT r.code, s.code AS survey_code, r.period_minutes, r.wbgt_milli, "
            "r.location, r.actor, r.created_at FROM heat_stress_readings r "
            "JOIN heat_stress_surveys s ON s.id = r.survey_id ORDER BY r.code"
        ),
    }


def respirator_sections(store: Store) -> dict[str, Any]:
    return {
        "respirator_fit_tests": store.rows(
            "SELECT code, worker, area, mask_model, mask_size, kind, method, "
            "tested_on, required_factor, status, overall_factor, verdict, "
            "next_due_on, notes, actor, created_at FROM respirator_fit_tests "
            "ORDER BY code"
        ),
        "respirator_fit_exercises": store.rows(
            "SELECT e.code, t.code AS test_code, e.exercise, e.fit_factor, "
            "e.result, e.actor, e.created_at FROM respirator_fit_exercises e "
            "JOIN respirator_fit_tests t ON t.id = e.test_id ORDER BY e.code"
        ),
    }


def loto_sections(store: Store) -> dict[str, Any]:
    return {
        "loto_procedures": store.rows(
            "SELECT code, equipment, area, revision, status, reviewed_on, "
            "next_review_due_on, notes, actor, created_at FROM loto_procedures "
            "ORDER BY code"
        ),
        "loto_energy_sources": store.rows(
            "SELECT e.code, p.code AS procedure_code, e.energy_kind, "
            "e.isolation_point, e.lock_device, e.verification, e.actor, "
            "e.created_at FROM loto_energy_sources e "
            "JOIN loto_procedures p ON p.id = e.procedure_id ORDER BY e.code"
        ),
        "loto_audits": store.rows(
            "SELECT a.code, p.code AS procedure_code, a.auditor, a.audited_on, "
            "a.result, a.findings, a.actor, a.created_at FROM loto_audits a "
            "JOIN loto_procedures p ON p.id = a.procedure_id ORDER BY a.code"
        ),
    }


def hot_work_sections(store: Store) -> dict[str, Any]:
    return {
        "hot_work_permits": store.rows(
            "SELECT code, area, location, work_kind, valid_on, valid_minutes, "
            "status, fire_watch, started_at, work_ended_at, watch_ended_at, "
            "notes, actor, created_at FROM hot_work_permits ORDER BY code"
        ),
        "hot_work_checks": store.rows(
            "SELECT c.code, p.code AS permit_code, c.check_kind, c.result, "
            "c.checked_by, c.actor, c.created_at FROM hot_work_checks c "
            "JOIN hot_work_permits p ON p.id = c.permit_id ORDER BY c.code"
        ),
    }


def dust_sections(store: Store) -> dict[str, Any]:
    return {
        "dust_inspections": store.rows(
            "SELECT code, unit, area, inspected_on, differential_pressure_pa, "
            "inlet_temp_c, status, verdict, notes, actor, created_at "
            "FROM dust_inspections ORDER BY code"
        ),
        "dust_findings": store.rows(
            "SELECT f.code, i.code AS inspection_code, f.component, "
            "f.condition, f.note, f.actor, f.created_at FROM dust_findings f "
            "JOIN dust_inspections i ON i.id = f.inspection_id ORDER BY f.code"
        ),
    }


def forklift_sections(store: Store) -> dict[str, Any]:
    return {
        "forklift_inspections": store.rows(
            "SELECT code, truck, operator, inspected_on, shift, hour_meter, "
            "status, verdict, notes, actor, created_at "
            "FROM forklift_inspections ORDER BY code"
        ),
        "forklift_findings": store.rows(
            "SELECT f.code, i.code AS inspection_code, f.component, "
            "f.condition, f.note, f.actor, f.created_at FROM forklift_findings f "
            "JOIN forklift_inspections i ON i.id = f.inspection_id ORDER BY f.code"
        ),
    }


def sequence_sections(store: Store) -> dict[str, Any]:
    return {
        "sequence_plans": store.rows(
            "SELECT code, furnace_code, planned_on, status, start_minute, "
            "notes, actor, created_at FROM sequence_plans ORDER BY code"
        ),
        "sequence_steps": store.rows(
            "SELECT s.code, p.code AS plan_code, s.position, s.heat_code, "
            "s.alloy_family, s.charge_kg, s.melt_minutes, s.due_minute, "
            "s.status, s.actor, s.created_at FROM sequence_steps s "
            "JOIN sequence_plans p ON p.id = s.plan_id ORDER BY s.code"
        ),
        "changeover_rules": store.rows(
            "SELECT code, from_family, to_family, minutes, flush_kg, "
            "actor, created_at FROM changeover_rules ORDER BY code"
        ),
    }


def charge_sections(store: Store) -> dict[str, Any]:
    return {
        "charge_plans": store.rows(
            "SELECT code, alloy_code, element, total_kg, min_bp, max_bp, "
            "status, notes, actor, created_at FROM charge_plans ORDER BY code"
        ),
        "charge_candidates": store.rows(
            "SELECT c.code, p.code AS plan_code, c.material, "
            "c.cost_cents_per_kg, c.element_bp, c.available_kg, "
            "c.carbon_milli_kg_per_kg, c.actor, c.created_at "
            "FROM charge_candidates c JOIN charge_plans p ON p.id = c.plan_id "
            "ORDER BY c.code"
        ),
        "charge_blends": store.rows(
            "SELECT b.code, p.code AS plan_code, b.candidate_code, b.kg, "
            "b.actor, b.created_at FROM charge_blends b "
            "JOIN charge_plans p ON p.id = b.plan_id ORDER BY b.code"
        ),
    }


def cooling_sections(store: Store) -> dict[str, Any]:
    return {
        "cooling_systems": store.rows(
            "SELECT code, name, kind, serves, volume_litres, flow_litres_min, "
            "status, ph_min_milli, ph_max_milli, conductivity_max_us, "
            "hardness_max_mg_l, cycles_max_milli, test_interval_days, "
            "notes, actor, created_at FROM cooling_systems ORDER BY code"
        ),
        "water_tests": store.rows(
            "SELECT t.code, s.code AS system_code, t.tested_on, t.ph_milli, "
            "t.conductivity_us, t.makeup_conductivity_us, t.hardness_mg_l, "
            "t.chlorine_milli_mg_l, t.verdict, t.cycles_milli, t.actor, "
            "t.created_at FROM water_tests t "
            "JOIN cooling_systems s ON s.id = t.system_id ORDER BY t.code"
        ),
        "water_treatments": store.rows(
            "SELECT t.code, s.code AS system_code, t.kind, t.treated_on, "
            "t.quantity_milli, t.unit, t.cost_cents, t.notes, t.actor, "
            "t.created_at FROM water_treatments t "
            "JOIN cooling_systems s ON s.id = t.system_id ORDER BY t.code"
        ),
    }


def air_sections(store: Store) -> dict[str, Any]:
    return {
        "compressors": store.rows(
            "SELECT code, name, kind, rated_kw_milli, rated_flow_litres_min, "
            "header_pressure_deci_kpa, specific_power_milli_kw_per_m3_min, "
            "energy_cents_per_kwh, running_hours_milli, status, notes, "
            "actor, created_at FROM compressors ORDER BY code"
        ),
        "air_leaks": store.rows(
            "SELECT l.code, c.code AS compressor_code, l.location, "
            "l.orifice_milli_mm, l.pressure_deci_kpa, l.flow_litres_min_milli, "
            "l.severity, l.status, l.found_on, l.repaired_on, "
            "l.repair_cost_cents, l.notes, l.actor, l.created_at "
            "FROM air_leaks l LEFT JOIN compressors c ON c.id = l.compressor_id "
            "ORDER BY l.code"
        ),
        "air_readings": store.rows(
            "SELECT r.code, c.code AS compressor_code, r.read_on, "
            "r.pressure_deci_kpa, r.dew_point_milli_c, r.flow_litres_min, "
            "r.energy_kwh_milli, r.actor, r.created_at FROM air_readings r "
            "JOIN compressors c ON c.id = r.compressor_id ORDER BY r.code"
        ),
    }


def burner_sections(store: Store) -> dict[str, Any]:
    return {
        "burners": store.rows(
            "SELECT code, name, kind, furnace_code, rated_kw_milli, status, "
            "oxygen_min_bp, oxygen_max_bp, co_max_ppm, "
            "safety_test_interval_days, notes, actor, created_at "
            "FROM burners ORDER BY code"
        ),
        "flue_readings": store.rows(
            "SELECT r.code, b.code AS burner_code, r.read_on, r.oxygen_bp, "
            "r.co_ppm, r.flue_temp_c, r.excess_air_bp, r.verdict, r.actor, "
            "r.created_at FROM flue_readings r "
            "JOIN burners b ON b.id = r.burner_id ORDER BY r.code"
        ),
        "burner_safety_tests": store.rows(
            "SELECT t.code, b.code AS burner_code, t.kind, t.tested_on, "
            "t.result, t.next_due_on, t.notes, t.actor, t.created_at "
            "FROM burner_safety_tests t "
            "JOIN burners b ON b.id = t.burner_id ORDER BY t.code"
        ),
    }


def quench_sections(store: Store) -> dict[str, Any]:
    return {
        "quench_tanks": store.rows(
            "SELECT code, name, medium, volume_litres, status, temp_min_c, "
            "temp_max_c, concentration_min_bp, concentration_max_bp, "
            "agitation_min_litres_min, test_interval_days, notes, actor, "
            "created_at FROM quench_tanks ORDER BY code"
        ),
        "quench_tests": store.rows(
            "SELECT t.code, q.code AS tank_code, t.tested_on, t.temp_c, "
            "t.concentration_bp, t.agitation_litres_min, t.verdict, "
            "t.actor, t.created_at FROM quench_tests t "
            "JOIN quench_tanks q ON q.id = t.tank_id ORDER BY t.code"
        ),
        "quench_loads": store.rows(
            "SELECT l.code, q.code AS tank_code, l.part_number, l.mass_kg, "
            "l.entry_temp_c, l.loaded_on, l.bath_temp_after_c, l.notes, "
            "l.actor, l.created_at FROM quench_loads l "
            "JOIN quench_tanks q ON q.id = l.tank_id ORDER BY l.code"
        ),
    }


def blast_sections(store: Store) -> dict[str, Any]:
    return {
        "blast_machines": store.rows(
            "SELECT code, name, kind, status, media_kind, media_size_milli_mm, "
            "wheel_kw_milli, profile_min_milli_mm, profile_max_milli_mm, "
            "notes, actor, created_at FROM blast_machines ORDER BY code"
        ),
        "blast_runs": store.rows(
            "SELECT r.code, m.code AS machine_code, r.part_number, r.quantity, "
            "r.run_on, r.minutes, r.grade, r.profile_milli_mm, r.verdict, "
            "r.actor, r.created_at FROM blast_runs r "
            "JOIN blast_machines m ON m.id = r.machine_id ORDER BY r.code"
        ),
        "media_topups": store.rows(
            "SELECT t.code, m.code AS machine_code, t.topped_on, t.kg, "
            "t.cost_cents, t.notes, t.actor, t.created_at FROM media_topups t "
            "JOIN blast_machines m ON m.id = t.machine_id ORDER BY t.code"
        ),
    }


def coil_sections(store: Store) -> dict[str, Any]:
    return {
        "induction_coils": store.rows(
            "SELECT code, furnace_code, turns, rated_kw_milli, status, "
            "insulation_min_megaohm_milli, outlet_temp_max_c, "
            "test_interval_days, notes, actor, created_at "
            "FROM induction_coils ORDER BY code"
        ),
        "coil_tests": store.rows(
            "SELECT t.code, c.code AS coil_code, t.tested_on, "
            "t.insulation_megaohm_milli, t.outlet_temp_c, t.inlet_temp_c, "
            "t.verdict, t.actor, t.created_at FROM coil_tests t "
            "JOIN induction_coils c ON c.id = t.coil_id ORDER BY t.code"
        ),
        "coil_repairs": store.rows(
            "SELECT r.code, c.code AS coil_code, r.repaired_on, "
            "r.description, r.cost_cents, r.downtime_minutes, r.actor, "
            "r.created_at FROM coil_repairs r "
            "JOIN induction_coils c ON c.id = r.coil_id ORDER BY r.code"
        ),
    }


def coating_sections(store: Store) -> dict[str, Any]:
    return {
        "coating_lines": store.rows(
            "SELECT code, name, kind, status, film_min_micron, "
            "film_max_micron, cure_min_c, cure_max_c, notes, actor, "
            "created_at FROM coating_lines ORDER BY code"
        ),
        "coating_runs": store.rows(
            "SELECT r.code, l.code AS line_code, r.part_number, "
            "r.quantity, r.run_on, r.film_micron, r.cure_temp_c, "
            "r.verdict, r.actor, r.created_at FROM coating_runs r "
            "JOIN coating_lines l ON l.id = r.line_id ORDER BY r.code"
        ),
        "coating_materials": store.rows(
            "SELECT m.code, l.code AS line_code, m.used_on, m.kg, "
            "m.cost_cents, m.notes, m.actor, m.created_at "
            "FROM coating_materials m "
            "JOIN coating_lines l ON l.id = m.line_id ORDER BY m.code"
        ),
    }


def reclaim_sections(store: Store) -> dict[str, Any]:
    return {
        "reclaimers": store.rows(
            "SELECT code, name, kind, status, capacity_kg_per_hour, "
            "recovery_min_bp, loi_max_bp, notes, actor, created_at "
            "FROM reclaimers ORDER BY code"
        ),
        "reclaim_batches": store.rows(
            "SELECT b.code, r.code AS reclaimer_code, b.run_on, "
            "b.input_kg, b.output_kg, b.loi_bp, b.verdict, b.actor, "
            "b.created_at FROM reclaim_batches b "
            "JOIN reclaimers r ON r.id = b.reclaimer_id ORDER BY b.code"
        ),
        "reclaim_energy": store.rows(
            "SELECT e.code, r.code AS reclaimer_code, e.used_on, "
            "e.kwh_milli, e.cost_cents, e.notes, e.actor, e.created_at "
            "FROM reclaim_energy e "
            "JOIN reclaimers r ON r.id = e.reclaimer_id ORDER BY e.code"
        ),
    }


def core_store_sections(store: Store) -> dict[str, Any]:
    return {
        "core_stores": store.rows(
            "SELECT code, name, status, humidity_max_bp, "
            "shelf_life_days, notes, actor, created_at "
            "FROM core_stores ORDER BY code"
        ),
        "core_batches": store.rows(
            "SELECT b.code, s.code AS store_code, b.part_number, "
            "b.quantity, b.stored_on, b.status, b.actor, b.created_at "
            "FROM core_batches b "
            "JOIN core_stores s ON s.id = b.store_id ORDER BY b.code"
        ),
        "core_store_readings": store.rows(
            "SELECT r.code, s.code AS store_code, r.read_on, "
            "r.humidity_bp, r.temperature_c, r.verdict, r.actor, "
            "r.created_at FROM core_store_readings r "
            "JOIN core_stores s ON s.id = r.store_id ORDER BY r.code"
        ),
    }


def fettling_sections(store: Store) -> dict[str, Any]:
    return {
        "fettling_cells": store.rows(
            "SELECT code, name, status, wheel_kind, "
            "wheel_diameter_min_mm, extraction_min_milli_ms, notes, "
            "actor, created_at FROM fettling_cells ORDER BY code"
        ),
        "wheel_checks": store.rows(
            "SELECT w.code, c.code AS cell_code, w.checked_on, "
            "w.wheel_diameter_mm, w.extraction_milli_ms, w.result, "
            "w.actor, w.created_at FROM wheel_checks w "
            "JOIN fettling_cells c ON c.id = w.cell_id ORDER BY w.code"
        ),
        "fettling_shifts": store.rows(
            "SELECT s.code, c.code AS cell_code, s.part_number, "
            "s.quantity, s.minutes, s.worked_on, s.actor, s.created_at "
            "FROM fettling_shifts s "
            "JOIN fettling_cells c ON c.id = s.cell_id ORDER BY s.code"
        ),
    }


def shakeout_sections(store: Store) -> dict[str, Any]:
    return {
        "shakeout_lines": store.rows(
            "SELECT code, name, status, temp_max_c, "
            "cooling_min_minutes, notes, actor, created_at "
            "FROM shakeout_lines ORDER BY code"
        ),
        "shakeout_runs": store.rows(
            "SELECT r.code, l.code AS line_code, r.part_number, "
            "r.quantity, r.run_on, r.temp_c, r.cooling_minutes, "
            "r.verdict, r.actor, r.created_at FROM shakeout_runs r "
            "JOIN shakeout_lines l ON l.id = r.line_id ORDER BY r.code"
        ),
        "sand_returns": store.rows(
            "SELECT s.code, l.code AS line_code, s.returned_on, "
            "s.kg, s.notes, s.actor, s.created_at FROM sand_returns s "
            "JOIN shakeout_lines l ON l.id = s.line_id ORDER BY s.code"
        ),
    }


def dispatch_sections(store: Store) -> dict[str, Any]:
    return {
        "dispatch_bays": store.rows(
            "SELECT code, name, status, weight_limit_kg, notes, "
            "actor, created_at FROM dispatch_bays ORDER BY code"
        ),
        "loadings": store.rows(
            "SELECT l.code, b.code AS bay_code, l.vehicle_ref, "
            "l.loaded_on, l.weight_kg, l.quantity, l.restraint, "
            "l.verdict, l.actor, l.created_at FROM loadings l "
            "JOIN dispatch_bays b ON b.id = l.bay_id ORDER BY l.code"
        ),
        "bay_checks": store.rows(
            "SELECT c.code, b.code AS bay_code, c.checked_on, "
            "c.result, c.notes, c.actor, c.created_at FROM bay_checks c "
            "JOIN dispatch_bays b ON b.id = c.bay_id ORDER BY c.code"
        ),
    }


def pattern_rack_sections(store: Store) -> dict[str, Any]:
    return {
        "pattern_racks": store.rows(
            "SELECT code, name, status, capacity, notes, actor, "
            "created_at FROM pattern_racks ORDER BY code"
        ),
        "pattern_inspections": store.rows(
            "SELECT i.code, r.code AS rack_code, i.pattern_code, "
            "i.inspected_on, i.condition, i.notes, i.actor, i.created_at "
            "FROM pattern_inspections i "
            "JOIN pattern_racks r ON r.id = i.rack_id ORDER BY i.code"
        ),
        "pattern_repairs": store.rows(
            "SELECT p.code, r.code AS rack_code, p.pattern_code, "
            "p.opened_on, p.status, p.cost_cents, p.notes, p.actor, "
            "p.created_at FROM pattern_repairs p "
            "JOIN pattern_racks r ON r.id = p.rack_id ORDER BY p.code"
        ),
        "pattern_loans": store.rows(
            "SELECT l.code, r.code AS rack_code, l.pattern_code, "
            "l.borrower, l.loaned_on, l.due_on, l.returned_on, "
            "l.status, l.actor, l.created_at FROM pattern_loans l "
            "JOIN pattern_racks r ON r.id = l.rack_id ORDER BY l.code"
        ),
    }


_GROWTH_EXPORTS = (
    ndt_sections,
    mechanical_sections,
    microstructure_sections,
    gating_sections,
    thermal_sections,
    declaration_sections,
    lifting_sections,
    vibration_sections,
    oil_sections,
    kaizen_sections,
    five_s_sections,
    silica_sections,
    noise_sections,
    heat_stress_sections,
    respirator_sections,
    loto_sections,
    hot_work_sections,
    dust_sections,
    forklift_sections,
    sequence_sections,
    charge_sections,
    cooling_sections,
    air_sections,
    burner_sections,
    quench_sections,
    blast_sections,
    coil_sections,
    coating_sections,
    reclaim_sections,
    core_store_sections,
    fettling_sections,
    shakeout_sections,
    dispatch_sections,
    pattern_rack_sections,
)


def growth_sections(store: Store) -> dict[str, Any]:
    """Every growth-module export section, merged in module order.
    New growth areas register here once instead of widening the
    bundle assembler's import and spread lists."""
    merged: dict[str, Any] = {}
    for export in _GROWTH_EXPORTS:
        merged.update(export(store))
    return merged
