"""JSON export sections for the plant-floor modules added after
the growth sections. Bundles use business codes, never row ids,
so a bundle can move between databases."""

from typing import Any

from meltmark.store import Store


def simulation_sections(store: Store) -> dict[str, Any]:
    return {
        "simulation_runs": store.rows(
            "SELECT code, part_number, alloy_code, software, mesh_elements, "
            "pouring_temp_c, mould_temp_c, predicted_shrinkage_bp, "
            "predicted_porosity_bp, status, run_on, notes, actor, created_at "
            "FROM simulation_runs ORDER BY code"
        ),
        "simulation_findings": store.rows(
            "SELECT f.code, r.code AS run_code, f.kind, f.location, "
            "f.severity_bp, f.disposition, f.notes, f.actor, f.created_at "
            "FROM simulation_findings f "
            "JOIN simulation_runs r ON r.id = f.run_id ORDER BY f.code"
        ),
        "simulation_actuals": store.rows(
            "SELECT a.code, r.code AS run_code, a.lot_code, a.quantity, "
            "a.scrap_quantity, a.actual_porosity_bp, a.porosity_error_bp, "
            "a.verdict, a.compared_on, a.actor, a.created_at "
            "FROM simulation_actuals a "
            "JOIN simulation_runs r ON r.id = a.run_id ORDER BY a.code"
        ),
    }


def lev_sections(store: Store) -> dict[str, Any]:
    return {
        "lev_hoods": store.rows(
            "SELECT code, name, area, kind, design_velocity_milli_ms, "
            "duct_diameter_mm, status, notes, actor, created_at "
            "FROM lev_hoods ORDER BY code"
        ),
        "lev_readings": store.rows(
            "SELECT r.code, h.code AS hood_code, r.read_on, "
            "r.face_velocity_milli_ms, r.duct_pressure_pa, r.verdict, "
            "r.notes, r.actor, r.created_at FROM lev_readings r "
            "JOIN lev_hoods h ON h.id = r.hood_id ORDER BY r.code"
        ),
        "lev_filter_changes": store.rows(
            "SELECT f.code, h.code AS hood_code, f.kind, f.changed_on, "
            "f.pressure_drop_pa, f.cost_cents, f.notes, f.actor, "
            "f.created_at FROM lev_filter_changes f "
            "JOIN lev_hoods h ON h.id = f.hood_id ORDER BY f.code"
        ),
    }


def lubrication_sections(store: Store) -> dict[str, Any]:
    return {
        "lube_points": store.rows(
            "SELECT code, name, asset_code, lubricant, kind, "
            "interval_days, dose_ml, status, notes, actor, created_at "
            "FROM lube_points ORDER BY code"
        ),
        "lube_completions": store.rows(
            "SELECT c.code, p.code AS point_code, c.done_on, "
            "c.quantity_ml, c.condition, c.notes, c.actor, "
            "c.created_at FROM lube_completions c "
            "JOIN lube_points p ON p.id = c.point_id ORDER BY c.code"
        ),
    }


def bulk_gas_sections(store: Store) -> dict[str, Any]:
    return {
        "gas_tanks": store.rows(
            "SELECT code, name, gas, capacity_litres, reorder_litres, "
            "status, notes, actor, created_at FROM gas_tanks ORDER BY code"
        ),
        "gas_events": store.rows(
            "SELECT e.code, t.code AS tank_code, e.kind, e.litres, "
            "e.event_on, e.cost_cents, e.notes, e.actor, e.created_at "
            "FROM gas_events e JOIN gas_tanks t ON t.id = e.tank_id "
            "ORDER BY e.code"
        ),
    }


def degassing_sections(store: Store) -> dict[str, Any]:
    return {
        "degassers": store.rows(
            "SELECT code, name, kind, rotor_rpm, hydrogen_limit_milli, "
            "status, notes, actor, created_at FROM degassers ORDER BY code"
        ),
        "degas_treatments": store.rows(
            "SELECT t.code, d.code AS degasser_code, t.heat_code, "
            "t.alloy_code, t.minutes, t.hydrogen_before_milli, "
            "t.hydrogen_after_milli, t.verdict, t.treated_on, t.notes, "
            "t.actor, t.created_at FROM degas_treatments t "
            "JOIN degassers d ON d.id = t.degasser_id ORDER BY t.code"
        ),
    }


def shell_room_sections(store: Store) -> dict[str, Any]:
    return {
        "shell_builds": store.rows(
            "SELECT code, part_number, pattern_code, target_layers, "
            "status, started_on, notes, actor, created_at "
            "FROM shell_builds ORDER BY code"
        ),
        "shell_layers": store.rows(
            "SELECT l.code, b.code AS build_code, l.layer_no, l.kind, "
            "l.slurry, l.stucco, l.dried_minutes, l.applied_on, "
            "l.notes, l.actor, l.created_at FROM shell_layers l "
            "JOIN shell_builds b ON b.id = l.build_id ORDER BY l.code"
        ),
    }


def surcharge_sections(store: Store) -> dict[str, Any]:
    return {
        "surcharge_indexes": store.rows(
            "SELECT code, name, metal, base_cents_per_kg, status, "
            "notes, actor, created_at FROM surcharge_indexes ORDER BY code"
        ),
        "surcharge_points": store.rows(
            "SELECT p.code, i.code AS index_code, p.period, "
            "p.value_cents_per_kg, p.notes, p.actor, p.created_at "
            "FROM surcharge_points p "
            "JOIN surcharge_indexes i ON i.id = p.index_id ORDER BY p.code"
        ),
    }


def core_shooter_sections(store: Store) -> dict[str, Any]:
    return {
        "core_shooters": store.rows(
            "SELECT code, name, kind, amine_limit_milli_ppm, status, "
            "notes, actor, created_at FROM core_shooters ORDER BY code"
        ),
        "shooter_shots": store.rows(
            "SELECT s.code, m.code AS shooter_code, s.core_box, "
            "s.part_number, s.sand_kg, s.amine_ml, s.cure_seconds, "
            "s.good_cores, s.scrap_cores, s.shot_on, s.notes, "
            "s.actor, s.created_at FROM shooter_shots s "
            "JOIN core_shooters m ON m.id = s.shooter_id ORDER BY s.code"
        ),
        "scrubber_readings": store.rows(
            "SELECT r.code, m.code AS shooter_code, r.read_on, "
            "r.amine_milli_ppm, r.verdict, r.notes, r.actor, "
            "r.created_at FROM scrubber_readings r "
            "JOIN core_shooters m ON m.id = r.shooter_id ORDER BY r.code"
        ),
    }


def surveillance_sections(store: Store) -> dict[str, Any]:
    return {
        "surveillance_programmes": store.rows(
            "SELECT code, name, kind, interval_days, status, notes, "
            "actor, created_at FROM surveillance_programmes ORDER BY code"
        ),
        "surveillance_enrolments": store.rows(
            "SELECT e.code, p.code AS programme_code, e.employee_code, "
            "e.enrolled_on, e.status, e.notes, e.actor, e.created_at "
            "FROM surveillance_enrolments e "
            "JOIN surveillance_programmes p ON p.id = e.programme_id "
            "ORDER BY e.code"
        ),
        "surveillance_tests": store.rows(
            "SELECT t.code, e.code AS enrolment_code, t.tested_on, "
            "t.result, t.next_due_on, t.notes, t.actor, t.created_at "
            "FROM surveillance_tests t "
            "JOIN surveillance_enrolments e ON e.id = t.enrolment_id "
            "ORDER BY t.code"
        ),
        "surveillance_referrals": store.rows(
            "SELECT r.code, t.code AS test_code, r.opened_on, "
            "r.due_on, r.status, r.closed_on, r.notes, r.actor, "
            "r.created_at FROM surveillance_referrals r "
            "JOIN surveillance_tests t ON t.id = r.test_id ORDER BY r.code"
        ),
    }


def tool_crib_sections(store: Store) -> dict[str, Any]:
    return {
        "crib_items": store.rows(
            "SELECT code, name, kind, location, replacement_cents, "
            "status, notes, actor, created_at FROM crib_items ORDER BY code"
        ),
        "crib_issues": store.rows(
            "SELECT s.code, i.code AS item_code, s.issued_to, "
            "s.job_ref, s.issued_on, s.due_on, s.returned_on, "
            "s.condition, s.notes, s.actor, s.created_at "
            "FROM crib_issues s JOIN crib_items i ON i.id = s.item_id "
            "ORDER BY s.code"
        ),
    }


def wax_room_sections(store: Store) -> dict[str, Any]:
    return {
        "wax_injectors": store.rows(
            "SELECT code, name, temp_min_c, temp_max_c, status, "
            "notes, actor, created_at FROM wax_injectors ORDER BY code"
        ),
        "wax_batches": store.rows(
            "SELECT code, kind, kg, ash_bp, received_on, status, "
            "notes, actor, created_at FROM wax_batches ORDER BY code"
        ),
        "wax_injections": store.rows(
            "SELECT n.code, i.code AS injector_code, "
            "b.code AS batch_code, n.part_number, n.temp_c, "
            "n.good_patterns, n.scrap_patterns, n.wax_kg, "
            "n.injected_on, n.notes, n.actor, n.created_at "
            "FROM wax_injections n "
            "JOIN wax_injectors i ON i.id = n.injector_id "
            "JOIN wax_batches b ON b.id = n.batch_id ORDER BY n.code"
        ),
    }


def die_casting_sections(store: Store) -> dict[str, Any]:
    return {
        "die_cells": store.rows(
            "SELECT code, name, clamp_tonnes, status, notes, "
            "actor, created_at FROM die_cells ORDER BY code"
        ),
        "casting_dies": store.rows(
            "SELECT code, part_number, cavities, "
            "service_interval_shots, shots_since_service, status, "
            "notes, actor, created_at FROM casting_dies ORDER BY code"
        ),
        "die_casting_runs": store.rows(
            "SELECT r.code, c.code AS cell_code, d.code AS die_code, "
            "r.alloy_code, r.shots, r.good_castings, "
            "r.scrap_castings, r.cycle_seconds, r.die_temp_c, "
            "r.run_on, r.notes, r.actor, r.created_at "
            "FROM die_casting_runs r "
            "JOIN die_cells c ON c.id = r.cell_id "
            "JOIN casting_dies d ON d.id = r.die_id ORDER BY r.code"
        ),
    }


def grinding_sections(store: Store) -> dict[str, Any]:
    return {
        "grind_wheels": store.rows(
            "SELECT code, kind, diameter_mm, discard_mm, max_rpm, "
            "status, notes, actor, created_at FROM grind_wheels "
            "ORDER BY code"
        ),
        "grind_events": store.rows(
            "SELECT e.code, w.code AS wheel_code, e.event_kind, "
            "e.diameter_mm, e.verdict, e.machine_code, e.event_on, "
            "e.notes, e.actor, e.created_at FROM grind_events e "
            "JOIN grind_wheels w ON w.id = e.wheel_id ORDER BY e.code"
        ),
    }


def pass_sections(store: Store) -> dict[str, Any]:
    return {
        "site_passes": store.rows(
            "SELECT code, kind, person_name, company, host_code, "
            "induction_on, expires_on, status, notes, actor, "
            "created_at FROM site_passes ORDER BY code"
        ),
        "pass_events": store.rows(
            "SELECT e.code, p.code AS pass_code, e.event_kind, "
            "e.event_on, e.notes, e.actor, e.created_at "
            "FROM pass_events e "
            "JOIN site_passes p ON p.id = e.pass_id ORDER BY e.code"
        ),
    }


def climate_sections(store: Store) -> dict[str, Any]:
    return {
        "climate_zones": store.rows(
            "SELECT code, name, humidity_min_bp, humidity_max_bp, "
            "temp_min_c, temp_max_c, reading_interval_days, notes, "
            "actor, created_at FROM climate_zones ORDER BY code"
        ),
        "climate_readings": store.rows(
            "SELECT r.code, z.code AS zone_code, r.humidity_bp, "
            "r.temp_c, r.verdict, r.read_on, r.notes, r.actor, "
            "r.created_at FROM climate_readings r "
            "JOIN climate_zones z ON z.id = r.zone_id ORDER BY r.code"
        ),
    }


def brick_sections(store: Store) -> dict[str, Any]:
    return {
        "brick_batches": store.rows(
            "SELECT code, kind, shape, quantity, reorder_level, "
            "received_on, dried_on, notes, actor, created_at "
            "FROM brick_batches ORDER BY code"
        ),
        "brick_issues": store.rows(
            "SELECT i.code, b.code AS batch_code, i.quantity, "
            "i.job_code, i.issued_on, i.notes, i.actor, i.created_at "
            "FROM brick_issues i "
            "JOIN brick_batches b ON b.id = i.batch_id ORDER BY i.code"
        ),
    }


def booth_sections(store: Store) -> dict[str, Any]:
    return {
        "paint_booths": store.rows(
            "SELECT code, name, design_velocity_milli, "
            "max_pressure_pa, status, notes, actor, created_at "
            "FROM paint_booths ORDER BY code"
        ),
        "booth_readings": store.rows(
            "SELECT r.code, b.code AS booth_code, r.velocity_milli, "
            "r.pressure_pa, r.verdict, r.read_on, r.notes, r.actor, "
            "r.created_at FROM booth_readings r "
            "JOIN paint_booths b ON b.id = r.booth_id ORDER BY r.code"
        ),
        "booth_filter_changes": store.rows(
            "SELECT f.code, b.code AS booth_code, f.filter_kind, "
            "f.cost_cents, f.changed_on, f.notes, f.actor, "
            "f.created_at FROM booth_filter_changes f "
            "JOIN paint_booths b ON b.id = f.booth_id ORDER BY f.code"
        ),
    }


def extinguisher_sections(store: Store) -> dict[str, Any]:
    return {
        "extinguishers": store.rows(
            "SELECT code, location, kind, nominal_weight_g, "
            "manufactured_on, status, notes, actor, created_at "
            "FROM extinguishers ORDER BY code"
        ),
        "extinguisher_checks": store.rows(
            "SELECT c.code, e.code AS extinguisher_code, c.weight_g, "
            "c.pressure_ok, c.pin_sealed, c.verdict, c.checked_on, "
            "c.notes, c.actor, c.created_at FROM extinguisher_checks c "
            "JOIN extinguishers e ON e.id = c.extinguisher_id ORDER BY c.code"
        ),
        "extinguisher_services": store.rows(
            "SELECT s.code, e.code AS extinguisher_code, s.service_kind, "
            "s.cost_cents, s.serviced_on, s.notes, s.actor, s.created_at "
            "FROM extinguisher_services s "
            "JOIN extinguishers e ON e.id = s.extinguisher_id ORDER BY s.code"
        ),
    }


def steam_trap_sections(store: Store) -> dict[str, Any]:
    return {
        "steam_traps": store.rows(
            "SELECT code, location, kind, orifice_mm, pressure_kpa, "
            "status, notes, actor, created_at FROM steam_traps ORDER BY code"
        ),
        "trap_surveys": store.rows(
            "SELECT s.code, t.code AS trap_code, s.condition, "
            "s.steam_loss_milli_kg_h, s.surveyed_on, s.notes, s.actor, "
            "s.created_at FROM trap_surveys s "
            "JOIN steam_traps t ON t.id = s.trap_id ORDER BY s.code"
        ),
        "trap_repairs": store.rows(
            "SELECT r.code, t.code AS trap_code, r.cost_cents, "
            "r.repaired_on, r.notes, r.actor, r.created_at "
            "FROM trap_repairs r JOIN steam_traps t ON t.id = r.trap_id "
            "ORDER BY r.code"
        ),
    }


def vessel_sections(store: Store) -> dict[str, Any]:
    return {
        "pressure_vessels": store.rows(
            "SELECT code, location, kind, design_pressure_kpa, "
            "nominal_thickness_milli_mm, minimum_thickness_milli_mm, "
            "commissioned_on, status, notes, actor, created_at "
            "FROM pressure_vessels ORDER BY code"
        ),
        "vessel_readings": store.rows(
            "SELECT r.code, v.code AS vessel_code, r.point, "
            "r.thickness_milli_mm, r.measured_on, r.notes, r.actor, "
            "r.created_at FROM vessel_readings r "
            "JOIN pressure_vessels v ON v.id = r.vessel_id ORDER BY r.code"
        ),
        "vessel_examinations": store.rows(
            "SELECT e.code, v.code AS vessel_code, e.examination_kind, "
            "e.result, e.cost_cents, e.examined_on, e.notes, e.actor, "
            "e.created_at FROM vessel_examinations e "
            "JOIN pressure_vessels v ON v.id = e.vessel_id ORDER BY e.code"
        ),
    }


def thermography_sections(store: Store) -> dict[str, Any]:
    return {
        "thermography_surveys": store.rows(
            "SELECT code, asset_code, asset_kind, ambient_tenth_c, "
            "surveyed_on, notes, actor, created_at "
            "FROM thermography_surveys ORDER BY code"
        ),
        "thermography_hotspots": store.rows(
            "SELECT h.code, s.code AS survey_code, h.point, "
            "h.temperature_tenth_c, h.reference_tenth_c, h.load_bp, "
            "h.severity, h.resolved_on, h.notes, h.actor, h.created_at "
            "FROM thermography_hotspots h "
            "JOIN thermography_surveys s ON s.id = h.survey_id ORDER BY h.code"
        ),
    }


def blade_sections(store: Store) -> dict[str, Any]:
    return {
        "saw_blades": store.rows(
            "SELECT code, kind, diameter_mm, teeth, rated_cuts, "
            "cost_cents, status, notes, actor, created_at "
            "FROM saw_blades ORDER BY code"
        ),
        "blade_cuts": store.rows(
            "SELECT c.code, b.code AS blade_code, c.part_code, c.cuts, "
            "c.material, c.cut_on, c.notes, c.actor, c.created_at "
            "FROM blade_cuts c JOIN saw_blades b ON b.id = c.blade_id "
            "ORDER BY c.code"
        ),
        "blade_events": store.rows(
            "SELECT e.code, b.code AS blade_code, e.event, e.cost_cents, "
            "e.event_on, e.notes, e.actor, e.created_at "
            "FROM blade_events e JOIN saw_blades b ON b.id = e.blade_id "
            "ORDER BY e.code"
        ),
    }


def flask_sections(store: Store) -> dict[str, Any]:
    return {
        "moulding_flasks": store.rows(
            "SELECT code, material, length_mm, width_mm, depth_mm, "
            "rated_uses, cost_cents, status, notes, actor, created_at "
            "FROM moulding_flasks ORDER BY code"
        ),
        "flask_uses": store.rows(
            "SELECT u.code, f.code AS flask_code, u.mould_code, u.uses, "
            "u.used_on, u.notes, u.actor, u.created_at "
            "FROM flask_uses u JOIN moulding_flasks f ON f.id = u.flask_id "
            "ORDER BY u.code"
        ),
        "flask_events": store.rows(
            "SELECT e.code, f.code AS flask_code, e.event, e.cost_cents, "
            "e.event_on, e.notes, e.actor, e.created_at "
            "FROM flask_events e JOIN moulding_flasks f ON f.id = e.flask_id "
            "ORDER BY e.code"
        ),
    }


def filter_sections(store: Store) -> dict[str, Any]:
    return {
        "ceramic_filters": store.rows(
            "SELECT code, material, pore_ppi, size_mm, batch, "
            "cost_cents, status, notes, actor, created_at "
            "FROM ceramic_filters ORDER BY code"
        ),
        "filter_uses": store.rows(
            "SELECT u.code, f.code AS filter_code, u.heat_code, "
            "u.metal_kg, u.verdict, u.used_on, u.notes, u.actor, "
            "u.created_at FROM filter_uses u "
            "JOIN ceramic_filters f ON f.id = u.filter_id ORDER BY u.code"
        ),
    }


def ppe_sections(store: Store) -> dict[str, Any]:
    return {
        "ppe_items": store.rows(
            "SELECT code, kind, size, replacement_days, cost_cents, "
            "status, notes, actor, created_at FROM ppe_items ORDER BY code"
        ),
        "ppe_issues": store.rows(
            "SELECT i.code, p.code AS item_code, i.employee_code, "
            "i.issued_on, i.returned_on, i.condition, i.notes, "
            "i.actor, i.created_at FROM ppe_issues i "
            "JOIN ppe_items p ON p.id = i.item_id ORDER BY i.code"
        ),
    }


def sling_sections(store: Store) -> dict[str, Any]:
    return {
        "lifting_slings": store.rows(
            "SELECT code, kind, rated_kg, legs, exam_interval_days, "
            "cost_cents, status, notes, actor, created_at "
            "FROM lifting_slings ORDER BY code"
        ),
        "sling_exams": store.rows(
            "SELECT e.code, s.code AS sling_code, e.result, "
            "e.examined_on, e.notes, e.actor, e.created_at "
            "FROM sling_exams e JOIN lifting_slings s "
            "ON s.id = e.sling_id ORDER BY e.code"
        ),
    }


def tip_sections(store: Store) -> dict[str, Any]:
    return {
        "thermocouple_tips": store.rows(
            "SELECT code, tip_type, batch, cost_cents, status, "
            "notes, actor, created_at FROM thermocouple_tips ORDER BY code"
        ),
        "tip_readings": store.rows(
            "SELECT r.code, t.code AS tip_code, r.heat_code, "
            "r.reading_c, r.verdict, r.read_on, r.notes, r.actor, "
            "r.created_at FROM tip_readings r "
            "JOIN thermocouple_tips t ON t.id = r.tip_id ORDER BY r.code"
        ),
    }


def rod_sections(store: Store) -> dict[str, Any]:
    return {
        "stopper_rods": store.rows(
            "SELECT code, material, rated_heats, cost_cents, status, "
            "notes, actor, created_at FROM stopper_rods ORDER BY code"
        ),
        "rod_heats": store.rows(
            "SELECT h.code, r.code AS rod_code, h.heat_code, "
            "h.verdict, h.used_on, h.notes, h.actor, h.created_at "
            "FROM rod_heats h JOIN stopper_rods r "
            "ON r.id = h.rod_id ORDER BY h.code"
        ),
    }


_PLANT_EXPORTS = (
    simulation_sections,
    lev_sections,
    lubrication_sections,
    bulk_gas_sections,
    degassing_sections,
    shell_room_sections,
    surcharge_sections,
    core_shooter_sections,
    surveillance_sections,
    tool_crib_sections,
    wax_room_sections,
    die_casting_sections,
    grinding_sections,
    pass_sections,
    climate_sections,
    brick_sections,
    booth_sections,
    extinguisher_sections,
    steam_trap_sections,
    vessel_sections,
    thermography_sections,
    blade_sections,
    flask_sections,
    filter_sections,
    ppe_sections,
    sling_sections,
    tip_sections,
    rod_sections,
)


def plant_sections(store: Store) -> dict[str, Any]:
    """Every plant-floor export section, merged in registry order."""
    merged: dict[str, Any] = {}
    for export in _PLANT_EXPORTS:
        merged.update(export(store))
    return merged
