"""Bundle export for production entities, by business code throughout."""

from typing import Any

from meltmark.store import Store


def grouped_children(store: Store, sql: str, key: str) -> dict[int, list[dict[str, Any]]]:
    """Child rows grouped by their parent id, the id itself removed so the
    bundle carries business codes only. One query per child table."""
    grouped: dict[int, list[dict[str, Any]]] = {}
    for entry in store.rows(sql):
        grouped.setdefault(int(entry.pop(key)), []).append(entry)
    return grouped


def attach_children(
    parents: list[dict[str, Any]],
    children: dict[int, list[dict[str, Any]]],
    field: str,
) -> list[dict[str, Any]]:
    """Nest grouped child rows under each parent, dropping the parent id
    the grouping needed so no row id reaches the bundle."""
    for parent in parents:
        parent[field] = children.get(int(parent.pop("id")), [])
    return parents


def production_sections(store: Store) -> dict[str, Any]:
    return {
        "ladles": store.rows(
            "SELECT code, name, capacity_g, status, lining_heats, lining_limit, "
            "preheat_temp_c, last_preheat_at, created_at FROM ladles ORDER BY code"
        ),
        "molds": store.rows(
            "SELECT m.code, o.code AS order_code, t.code AS pattern_code, "
            "a.code AS alloy_code, m.cavities, m.casting_g, m.gating_g, m.riser_g, "
            "m.status, h.code AS heat_code, m.poured_g, m.created_at, m.poured_at, "
            "m.shakeout_at FROM molds m JOIN orders o ON o.id = m.order_id "
            "JOIN alloys a ON a.id = m.alloy_id "
            "LEFT JOIN tooling t ON t.id = m.pattern_id "
            "LEFT JOIN heats h ON h.id = m.heat_id ORDER BY m.code"
        ),
        "cores": store.rows(
            "SELECT c.code, m.code AS mold_code, t.code AS core_box_code, c.quantity, "
            "c.sand_g, c.binder_g, c.binder_kind, c.status, c.created_at FROM cores c "
            "JOIN molds m ON m.id = c.mold_id "
            "LEFT JOIN tooling t ON t.id = c.core_box_id ORDER BY c.code"
        ),
        "pours": _pours(store),
        "lots": _lots(store),
        **quality_sections(store),
    }


def quality_sections(store: Store) -> dict[str, Any]:
    plans = store.rows(
        "SELECT p.id, p.code, p.part_number, a.code AS alloy_code, p.revision, "
        "p.sample_size, p.status, p.created_at FROM inspection_plans p "
        "JOIN alloys a ON a.id = p.alloy_id ORDER BY p.code"
    )
    checks = grouped_children(
        store,
        "SELECT plan_id, name, kind, min_value, max_value, nominal_value "
        "FROM plan_checks ORDER BY plan_id, id",
        "plan_id",
    )
    attach_children(plans, checks, "checks")
    inspections = store.rows(
        "SELECT i.id, i.code, l.code AS lot_code, p.code AS plan_code, i.status, "
        "i.decision_reason, i.created_at, i.decided_at, i.decided_by "
        "FROM inspections i JOIN lots l ON l.id = i.lot_id "
        "JOIN inspection_plans p ON p.id = i.plan_id ORDER BY i.code"
    )
    results = grouped_children(
        store,
        "SELECT r.inspection_id, c.name AS check_name, r.measured_value, r.verdict, "
        "r.note, r.recorded_by, r.created_at FROM inspection_results r "
        "JOIN plan_checks c ON c.id = r.check_id ORDER BY r.id",
        "inspection_id",
    )
    attach_children(inspections, results, "results")
    return {
        "treatment_units": store.rows(
            "SELECT code, name, kind, max_load_g, status, created_at "
            "FROM treatment_units ORDER BY code"
        ),
        "treatment_cycles": store.rows(
            "SELECT c.code, u.code AS unit_code, l.code AS lot_code, c.kind, c.status, "
            "c.planned_start, c.planned_end, c.actual_start, c.actual_end, "
            "c.peak_temp_c, c.soak_minutes, c.load_g, c.hardness_hb, c.created_at "
            "FROM treatment_cycles c JOIN treatment_units u ON u.id = c.unit_id "
            "JOIN lots l ON l.id = c.lot_id ORDER BY c.code"
        ),
        "inspection_plans": plans,
        "inspections": inspections,
        "nonconformances": store.rows(
            "SELECT n.code, i.code AS inspection_code, l.code AS lot_code, "
            "n.reason_code, n.severity, n.status, n.disposition, n.description, "
            "n.created_at, n.closed_at, n.closed_by, n.closure_note "
            "FROM nonconformances n JOIN lots l ON l.id = n.lot_id "
            "LEFT JOIN inspections i ON i.id = n.inspection_id ORDER BY n.code"
        ),
    }


def _pours(store: Store) -> list[dict[str, Any]]:
    pours = store.rows(
        "SELECT p.id, p.code, h.code AS heat_code, l.code AS ladle_code, p.status, "
        "p.initial_temp_c, p.leftover_g, p.started_at, p.finished_at, p.created_at "
        "FROM pours p JOIN heats h ON h.id = p.heat_id "
        "JOIN ladles l ON l.id = p.ladle_id ORDER BY p.code"
    )
    molds = grouped_children(
        store,
        "SELECT pm.pour_id, m.code AS mold_code, pm.sequence, pm.poured_g, "
        "pm.temp_c, pm.poured_at FROM pour_molds pm JOIN molds m ON m.id = pm.mold_id "
        "ORDER BY pm.pour_id, pm.sequence",
        "pour_id",
    )
    readings = grouped_children(
        store,
        "SELECT r.pour_id, m.code AS mold_code, r.temp_c, r.recorded_at, r.actor "
        "FROM pour_readings r LEFT JOIN molds m ON m.id = r.mold_id ORDER BY r.id",
        "pour_id",
    )
    returns = grouped_children(
        store,
        "SELECT rc.pour_id, h.code AS heat_code, rc.mass_g, rc.created_at "
        "FROM return_consumptions rc JOIN heats h ON h.id = rc.heat_id ORDER BY rc.id",
        "pour_id",
    )
    for pour in pours:
        pour_id = int(pour.pop("id"))
        pour["molds"] = molds.get(pour_id, [])
        pour["readings"] = readings.get(pour_id, [])
        pour["return_consumptions"] = returns.get(pour_id, [])
    return pours


def _lots(store: Store) -> list[dict[str, Any]]:
    lots = store.rows(
        "SELECT l.id, l.code, m.code AS mold_code, o.code AS order_code, "
        "h.code AS heat_code, l.quantity_good, l.quantity_scrap, l.scrap_reason, "
        "l.status, l.created_at FROM lots l JOIN molds m ON m.id = l.mold_id "
        "JOIN orders o ON o.id = l.order_id "
        "LEFT JOIN heats h ON h.id = l.heat_id ORDER BY l.code"
    )
    steps = grouped_children(
        store,
        "SELECT lot_id, step, sequence, attempt, status, operator, started_at, "
        "completed_at, duration_minutes, reason_code FROM route_steps "
        "ORDER BY lot_id, attempt, sequence",
        "lot_id",
    )
    return attach_children(lots, steps, "route_steps")
