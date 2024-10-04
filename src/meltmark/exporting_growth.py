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
