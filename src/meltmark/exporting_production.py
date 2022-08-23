"""Bundle export for production entities, by business code throughout."""

from typing import Any

from meltmark.store import Store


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
    }
