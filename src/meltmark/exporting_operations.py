"""Bundle export for inventory, energy, maintenance and audit sections."""

from typing import Any

from meltmark.store import Store


def material_sections(store: Store) -> dict[str, Any]:
    lots = store.rows(
        "SELECT m.id, m.code, m.kind, m.supplier, m.grade, a.code AS alloy_code, "
        "m.received_g, m.remaining_g, m.cost_cents_per_kg, m.reorder_g, "
        "m.received_at, m.created_at FROM material_lots m "
        "LEFT JOIN alloys a ON a.id = m.alloy_id ORDER BY m.code"
    )
    chemistry: dict[int, list[dict[str, Any]]] = {}
    for entry in store.rows(
        "SELECT lot_id, element, bp FROM material_chemistry ORDER BY lot_id, element"
    ):
        chemistry.setdefault(int(entry.pop("lot_id")), []).append(entry)
    for lot in lots:
        lot["chemistry"] = chemistry.get(int(lot.pop("id")), [])
    return {
        "material_lots": lots,
        "material_consumptions": store.rows(
            "SELECT m.code AS lot_code, h.code AS heat_code, c.mass_g, c.mode, "
            "c.created_at FROM material_consumptions c "
            "JOIN material_lots m ON m.id = c.lot_id "
            "JOIN heats h ON h.id = c.heat_id ORDER BY c.id"
        ),
        "material_adjustments": store.rows(
            "SELECT m.code AS lot_code, a.delta_g, a.reason, a.actor, a.created_at "
            "FROM material_adjustments a JOIN material_lots m ON m.id = a.lot_id "
            "ORDER BY a.id"
        ),
    }
