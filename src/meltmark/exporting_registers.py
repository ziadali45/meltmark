"""JSON export sections for the late plant registers.
Bundles use business codes, never row ids, so a bundle can
move between databases."""

from typing import Any

from meltmark.store import Store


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
