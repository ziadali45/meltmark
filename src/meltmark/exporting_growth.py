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
