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


_PLANT_EXPORTS = (simulation_sections,)


def plant_sections(store: Store) -> dict[str, Any]:
    """Every plant-floor export section, merged in registry order."""
    merged: dict[str, Any] = {}
    for export in _PLANT_EXPORTS:
        merged.update(export(store))
    return merged
