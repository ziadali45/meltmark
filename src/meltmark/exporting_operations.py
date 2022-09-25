"""Bundle export for inventory, energy, maintenance and audit sections."""

from typing import Any

from meltmark.exporting_production import attach_children, grouped_children
from meltmark.store import Store


def material_sections(store: Store) -> dict[str, Any]:
    lots = store.rows(
        "SELECT m.id, m.code, m.kind, m.supplier, m.grade, a.code AS alloy_code, "
        "m.received_g, m.remaining_g, m.cost_cents_per_kg, m.reorder_g, "
        "m.received_at, m.created_at, s.code AS supplier_code, m.cert_ref "
        "FROM material_lots m LEFT JOIN alloys a ON a.id = m.alloy_id "
        "LEFT JOIN suppliers s ON s.id = m.supplier_id ORDER BY m.code"
    )
    chemistry = grouped_children(
        store,
        "SELECT lot_id, element, bp FROM material_chemistry ORDER BY lot_id, element",
        "lot_id",
    )
    attach_children(lots, chemistry, "chemistry")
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


def operation_sections(store: Store) -> dict[str, Any]:
    return {
        "meter_readings": store.rows(
            "SELECT asset_kind, asset_code, reading_milli_kwh, recorded_at, actor, "
            "created_at FROM meter_readings ORDER BY id"
        ),
        "energy_entries": store.rows(
            "SELECT e.source_kind, h.code AS heat_code, c.code AS cycle_code, "
            "e.asset_kind, e.asset_code, e.milli_kwh, e.price_cents_per_kwh, "
            "e.recorded_at, e.created_at FROM energy_entries e "
            "LEFT JOIN heats h ON h.id = e.heat_id "
            "LEFT JOIN treatment_cycles c ON c.id = e.cycle_id ORDER BY e.id"
        ),
        "maintenance_plans": store.rows(
            "SELECT code, asset_kind, asset_code, title, interval_days, "
            "interval_heats, lining_threshold, baseline_heats, last_done_at, "
            "next_due_at, status, created_at FROM maintenance_plans ORDER BY code"
        ),
        "work_orders": store.rows(
            "SELECT w.code, p.code AS plan_code, w.asset_kind, w.asset_code, w.kind, "
            "w.title, w.status, w.due_at, w.started_at, w.completed_at, "
            "w.downtime_minutes, w.notes, w.created_at FROM work_orders w "
            "LEFT JOIN maintenance_plans p ON p.id = w.plan_id ORDER BY w.code"
        ),
        "relining_records": store.rows(
            "SELECT w.code AS work_order_code, r.asset_kind, r.asset_code, "
            "r.previous_heats, r.lining_limit, r.completed_at, r.actor "
            "FROM relining_records r JOIN work_orders w ON w.id = r.work_order_id "
            "ORDER BY r.id"
        ),
        "audit": store.rows(
            "SELECT actor, action, entity, entity_code, detail, created_at FROM audit ORDER BY id"
        ),
    }
