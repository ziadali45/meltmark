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


def ppe_sections(store: Store) -> dict[str, Any]:
    return {
        "ppe_items": store.rows(
            "SELECT code, kind, size, replacement_days, cost_cents, "
            "status, notes, actor, created_at FROM ppe_items ORDER BY code"
        ),
        "ppe_issues": store.rows(
            "SELECT i.code, p.code AS item_code, i.employee_code, "
            "i.issued_on, i.returned_on, i.condition, i.notes, "
            "i.actor, i.created_at FROM ppe_issues i "
            "JOIN ppe_items p ON p.id = i.item_id ORDER BY i.code"
        ),
    }


def sling_sections(store: Store) -> dict[str, Any]:
    return {
        "lifting_slings": store.rows(
            "SELECT code, kind, rated_kg, legs, exam_interval_days, "
            "cost_cents, status, notes, actor, created_at "
            "FROM lifting_slings ORDER BY code"
        ),
        "sling_exams": store.rows(
            "SELECT e.code, s.code AS sling_code, e.result, "
            "e.examined_on, e.notes, e.actor, e.created_at "
            "FROM sling_exams e JOIN lifting_slings s "
            "ON s.id = e.sling_id ORDER BY e.code"
        ),
    }


def flask_sections(store: Store) -> dict[str, Any]:
    return {
        "moulding_flasks": store.rows(
            "SELECT code, material, length_mm, width_mm, depth_mm, "
            "rated_uses, cost_cents, status, notes, actor, created_at "
            "FROM moulding_flasks ORDER BY code"
        ),
        "flask_uses": store.rows(
            "SELECT u.code, f.code AS flask_code, u.mould_code, u.uses, "
            "u.used_on, u.notes, u.actor, u.created_at "
            "FROM flask_uses u JOIN moulding_flasks f ON f.id = u.flask_id "
            "ORDER BY u.code"
        ),
        "flask_events": store.rows(
            "SELECT e.code, f.code AS flask_code, e.event, e.cost_cents, "
            "e.event_on, e.notes, e.actor, e.created_at "
            "FROM flask_events e JOIN moulding_flasks f ON f.id = e.flask_id "
            "ORDER BY e.code"
        ),
    }


def filter_sections(store: Store) -> dict[str, Any]:
    return {
        "ceramic_filters": store.rows(
            "SELECT code, material, pore_ppi, size_mm, batch, "
            "cost_cents, status, notes, actor, created_at "
            "FROM ceramic_filters ORDER BY code"
        ),
        "filter_uses": store.rows(
            "SELECT u.code, f.code AS filter_code, u.heat_code, "
            "u.metal_kg, u.verdict, u.used_on, u.notes, u.actor, "
            "u.created_at FROM filter_uses u "
            "JOIN ceramic_filters f ON f.id = u.filter_id ORDER BY u.code"
        ),
    }
