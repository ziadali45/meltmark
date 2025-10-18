"""JSON export sections for finishing and dispatch modules:
fettling cells, shakeout lines, dispatch bays and pattern
racks. Bundles use business codes, never row ids."""

from typing import Any

from meltmark.store import Store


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


_FINISH_EXPORTS = (
    fettling_sections,
    shakeout_sections,
    dispatch_sections,
    pattern_rack_sections,
    coating_sections,
    reclaim_sections,
    blast_sections,
    core_store_sections,
    quench_sections,
    coil_sections,
)


def finish_sections(store: Store) -> dict[str, Any]:
    """Every finishing export section, merged in registry order."""
    merged: dict[str, Any] = {}
    for export in _FINISH_EXPORTS:
        merged.update(export(store))
    return merged
