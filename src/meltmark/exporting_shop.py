"""Bundle export for pattern shop, core shop, campaigns, SPC, cycle
counts and cost sections, by business code throughout."""

from typing import Any

from meltmark.exporting_production import attach_children, grouped_children
from meltmark.store import Store


def pattern_sections(store: Store) -> dict[str, Any]:
    dimensions = store.rows(
        "SELECT d.id, t.code AS tooling_code, d.name, d.nominal_um, "
        "d.tolerance_um FROM tooling_dimensions d "
        "JOIN tooling t ON t.id = d.tooling_id ORDER BY t.code, d.name"
    )
    readings = grouped_children(
        store,
        "SELECT dimension_id, code, measured_um, verdict, actor, measured_on, "
        "created_at FROM tooling_dimension_readings ORDER BY dimension_id, code",
        "dimension_id",
    )
    attach_children(dimensions, readings, "readings")
    return {
        "tooling_profiles": store.rows(
            "SELECT t.code AS tooling_code, p.storage_location, "
            "p.purchase_cost_cents, p.expected_castings, p.acquired_on, p.notes "
            "FROM tooling_profiles p JOIN tooling t ON t.id = p.tooling_id "
            "ORDER BY t.code"
        ),
        "tooling_inspections": store.rows(
            "SELECT i.code, t.code AS tooling_code, i.kind, i.result, "
            "i.inspected_on, i.next_due_on, i.inspector, i.notes, i.created_at "
            "FROM tooling_inspections i JOIN tooling t ON t.id = i.tooling_id "
            "ORDER BY i.code"
        ),
        "tooling_repairs": store.rows(
            "SELECT r.code, t.code AS tooling_code, r.description, r.cost_cents, "
            "r.status, r.started_on, r.completed_on, r.vendor, r.created_at "
            "FROM tooling_repairs r JOIN tooling t ON t.id = r.tooling_id "
            "ORDER BY r.code"
        ),
        "tooling_dimensions": dimensions,
        "tooling_usage": store.rows(
            "SELECT u.code, t.code AS tooling_code, m.code AS mold_code, "
            "u.castings, u.used_on, u.actor, u.notes, u.created_at "
            "FROM tooling_usage u JOIN tooling t ON t.id = u.tooling_id "
            "LEFT JOIN molds m ON m.id = u.mold_id ORDER BY u.code"
        ),
    }


def core_sections(store: Store) -> dict[str, Any]:
    production = store.rows(
        "SELECT p.id, p.code, m.code AS machine_code, r.code AS recipe_code, "
        "t.code AS core_box_code, p.part_number, p.quantity_good, "
        "p.quantity_scrap, p.sand_g, p.produced_on, p.actor, p.created_at "
        "FROM core_production p "
        "LEFT JOIN core_machines m ON m.id = p.machine_id "
        "LEFT JOIN core_recipes r ON r.id = p.recipe_id "
        "LEFT JOIN tooling t ON t.id = p.core_box_id ORDER BY p.code"
    )
    defects = grouped_children(
        store,
        "SELECT production_id, code, reason, quantity, notes, created_at "
        "FROM core_defects ORDER BY production_id, code",
        "production_id",
    )
    attach_children(production, defects, "defects")
    return {
        "core_machines": store.rows(
            "SELECT code, name, kind, status, capacity_per_hour, created_at "
            "FROM core_machines ORDER BY code"
        ),
        "core_recipes": store.rows(
            "SELECT code, name, binder_kind, binder_bp, moisture_bp, "
            "cure_temp_c, cure_minutes, status, created_at "
            "FROM core_recipes ORDER BY code"
        ),
        "core_production": production,
        "core_issues": store.rows(
            "SELECT i.code, i.part_number, m.code AS mold_code, i.quantity, "
            "i.issued_on, i.actor, i.created_at FROM core_issues i "
            "JOIN molds m ON m.id = i.mold_id ORDER BY i.code"
        ),
        "core_assembly_checks": store.rows(
            "SELECT c.code, m.code AS mold_code, c.part_number, "
            "c.required_cores, c.found_cores, c.verdict, c.checked_on, "
            "c.actor, c.notes, c.created_at FROM core_assembly_checks c "
            "JOIN molds m ON m.id = c.mold_id ORDER BY c.code"
        ),
    }


def campaign_sections(store: Store) -> dict[str, Any]:
    return {
        "refractory_materials": store.rows(
            "SELECT code, name, kind, cost_cents_per_kg, status, created_at "
            "FROM refractory_materials ORDER BY code"
        ),
        "furnace_campaigns": store.rows(
            "SELECT c.code, f.code AS furnace_code, c.status, c.started_on, "
            "c.ended_on, c.end_reason, c.start_lining_heats, "
            "c.end_lining_heats, c.heat_limit, c.min_thickness_tenth_mm, "
            "c.max_days, c.notes, c.created_at FROM furnace_campaigns c "
            "JOIN furnaces f ON f.id = c.furnace_id ORDER BY c.code"
        ),
        "refractory_consumption": store.rows(
            "SELECT u.code, c.code AS campaign_code, m.code AS material_code, "
            "u.use_kind, u.mass_g, u.cost_cents, u.used_on, u.actor, "
            "u.created_at FROM refractory_consumption u "
            "JOIN furnace_campaigns c ON c.id = u.campaign_id "
            "JOIN refractory_materials m ON m.id = u.material_id ORDER BY u.code"
        ),
        "lining_readings": store.rows(
            "SELECT r.code, c.code AS campaign_code, r.location, "
            "r.thickness_tenth_mm, r.measured_on, r.actor, r.notes, "
            "r.created_at FROM lining_readings r "
            "JOIN furnace_campaigns c ON c.id = r.campaign_id ORDER BY r.code"
        ),
        "power_readings": store.rows(
            "SELECT p.code, f.code AS furnace_code, h.code AS heat_code, "
            "p.kind, p.voltage_v, p.current_tenth_a, p.power_tenth_kw, "
            "p.frequency_hz, p.recorded_at, p.actor, p.notes, p.created_at "
            "FROM power_readings p JOIN furnaces f ON f.id = p.furnace_id "
            "LEFT JOIN heats h ON h.id = p.heat_id ORDER BY p.code"
        ),
    }
