"""Bundle export for launch and improvement sections: APQP
programmes with their deliverables, gates, milestones and launch
readiness. Business codes only, never row ids."""

from typing import Any

from meltmark.store import Store


def apqp_sections(store: Store) -> dict[str, Any]:
    return {
        "apqp_programmes": store.rows(
            "SELECT code, part_number, revision, customer_code, title, phase, "
            "status, owner, sop_on, actor, created_at "
            "FROM apqp_programmes ORDER BY code"
        ),
        "apqp_deliverables": store.rows(
            "SELECT d.code, p.code AS programme_code, d.phase, d.title, d.owner, "
            "d.due_on, d.status, d.evidence, d.completed_on, d.actor, d.created_at "
            "FROM apqp_deliverables d JOIN apqp_programmes p ON p.id = d.programme_id "
            "ORDER BY d.code"
        ),
        "apqp_gates": store.rows(
            "SELECT g.code, p.code AS programme_code, g.phase, g.decision, "
            "g.reviewer, g.reviewed_on, g.conditions, g.actor, g.created_at "
            "FROM apqp_gates g JOIN apqp_programmes p ON p.id = g.programme_id "
            "ORDER BY g.code"
        ),
        "apqp_milestones": store.rows(
            "SELECT m.code, p.code AS programme_code, m.title, m.planned_on, "
            "m.forecast_on, m.actual_on, m.actor, m.created_at "
            "FROM apqp_milestones m JOIN apqp_programmes p ON p.id = m.programme_id "
            "ORDER BY m.code"
        ),
        "launch_readiness_items": store.rows(
            "SELECT r.code, p.code AS programme_code, r.area, r.title, r.owner, "
            "r.due_on, r.status, r.evidence, r.closed_on, r.actor, r.created_at "
            "FROM launch_readiness_items r "
            "JOIN apqp_programmes p ON p.id = r.programme_id ORDER BY r.code"
        ),
    }


def quality_cost_sections(store: Store) -> dict[str, Any]:
    return {
        "quality_cost_entries": store.rows(
            "SELECT code, category, subcategory, amount_cents, incurred_on, "
            "customer_code, part_number, source_ref, notes, status, void_reason, "
            "actor, created_at FROM quality_cost_entries ORDER BY code"
        ),
        "quality_cost_targets": store.rows(
            "SELECT code, period, category, target_cents, actor, created_at "
            "FROM quality_cost_targets ORDER BY period, category"
        ),
    }


def energy_mgmt_sections(store: Store) -> dict[str, Any]:
    return {
        "energy_budgets": store.rows(
            "SELECT code, asset_kind, asset_code, period, budget_milli_kwh, "
            "target_milli_kwh_per_tonne, actor, created_at "
            "FROM energy_budgets ORDER BY period, asset_code"
        ),
        "energy_reviews": store.rows(
            "SELECT code, period, reviewer, reviewed_on, summary, status, "
            "actor, created_at FROM energy_reviews ORDER BY code"
        ),
        "energy_review_actions": store.rows(
            "SELECT a.code, r.code AS review_code, a.title, a.owner, a.due_on, "
            "a.status, a.evidence, a.saving_milli_kwh, a.actor, a.created_at "
            "FROM energy_review_actions a "
            "JOIN energy_reviews r ON r.id = a.review_id ORDER BY a.code"
        ),
    }
