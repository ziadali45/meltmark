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


def supplier_dev_sections(store: Store) -> dict[str, Any]:
    return {
        "supplier_development_plans": store.rows(
            "SELECT p.code, s.code AS supplier_code, p.title, p.objective, p.status, "
            "p.owner, p.started_on, p.target_on, p.actor, p.created_at "
            "FROM supplier_development_plans p JOIN suppliers s ON s.id = p.supplier_id "
            "ORDER BY p.code"
        ),
        "supplier_visits": store.rows(
            "SELECT v.code, s.code AS supplier_code, v.visited_on, v.visitor, "
            "v.purpose, v.outcome, v.findings, v.next_visit_on, v.actor, v.created_at "
            "FROM supplier_visits v JOIN suppliers s ON s.id = v.supplier_id "
            "ORDER BY v.code"
        ),
        "supplier_improvement_projects": store.rows(
            "SELECT p.code, s.code AS supplier_code, d.code AS plan_code, p.title, "
            "p.baseline, p.target, p.status, p.owner, p.due_on, p.result, "
            "p.completed_on, p.actor, p.created_at "
            "FROM supplier_improvement_projects p "
            "JOIN suppliers s ON s.id = p.supplier_id "
            "LEFT JOIN supplier_development_plans d ON d.id = p.plan_id ORDER BY p.code"
        ),
        "supplier_phase_outs": store.rows(
            "SELECT x.code, s.code AS supplier_code, x.reason, x.notice_on, "
            "x.last_order_on, x.replacement_supplier_code, x.stock_cover_days, "
            "x.status, x.notes, x.actor, x.created_at "
            "FROM supplier_phase_outs x JOIN suppliers s ON s.id = x.supplier_id "
            "ORDER BY x.code"
        ),
    }


def planning_sections(store: Store) -> dict[str, Any]:
    return {
        "charge_profiles": store.rows(
            "SELECT code, part_number, charge_g_per_casting, yield_bp, "
            "cores_per_casting, actor, created_at FROM charge_profiles ORDER BY code"
        ),
        "charge_profile_lines": store.rows(
            "SELECT l.code, p.code AS profile_code, l.material_kind, l.share_bp, "
            "l.actor, l.created_at FROM charge_profile_lines l "
            "JOIN charge_profiles p ON p.id = l.profile_id ORDER BY l.code"
        ),
        "mrp_runs": store.rows(
            "SELECT code, horizon_days, run_on, status, notes, actor, created_at "
            "FROM mrp_runs ORDER BY code"
        ),
        "mrp_requirements": store.rows(
            "SELECT r.code, m.code AS run_code, r.kind, r.item_code, r.required_qty, "
            "r.on_hand_qty, r.shortage_qty, r.suggested_qty, r.need_by_on, "
            "r.actor, r.created_at FROM mrp_requirements r "
            "JOIN mrp_runs m ON m.id = r.run_id ORDER BY r.code"
        ),
    }


def capacity_sections(store: Store) -> dict[str, Any]:
    return {
        "capacity_resources": store.rows(
            "SELECT code, resource_kind, asset_code, hours_per_day, days_per_week, "
            "efficiency_bp, actor, created_at FROM capacity_resources ORDER BY code"
        ),
        "part_routings": store.rows(
            "SELECT code, part_number, resource_kind, minutes_per_casting, "
            "setup_minutes, actor, created_at FROM part_routings ORDER BY code"
        ),
        "capacity_scenarios": store.rows(
            "SELECT code, name, horizon_days, status, actor, created_at "
            "FROM capacity_scenarios ORDER BY code"
        ),
        "capacity_demands": store.rows(
            "SELECT d.code, s.code AS scenario_code, d.part_number, d.quantity, "
            "d.due_on, d.actor, d.created_at FROM capacity_demands d "
            "JOIN capacity_scenarios s ON s.id = d.scenario_id ORDER BY d.code"
        ),
        "capacity_evaluations": store.rows(
            "SELECT e.code, s.code AS scenario_code, e.resource_kind, "
            "e.required_minutes, e.available_minutes, e.utilisation_bp, "
            "e.evaluated_on, e.actor, e.created_at FROM capacity_evaluations e "
            "JOIN capacity_scenarios s ON s.id = e.scenario_id ORDER BY e.code"
        ),
    }


def scorecard_sections(store: Store) -> dict[str, Any]:
    return {
        "customer_scorecards": store.rows(
            "SELECT s.code, c.code AS customer_code, s.period, s.status, "
            "s.published_on, s.actor, s.created_at FROM customer_scorecards s "
            "JOIN customers c ON c.id = s.customer_id ORDER BY s.code"
        ),
        "scorecard_metrics": store.rows(
            "SELECT m.code, s.code AS scorecard_code, m.metric_kind, m.score_bp, "
            "m.weight_bp, m.note, m.actor, m.created_at FROM scorecard_metrics m "
            "JOIN customer_scorecards s ON s.id = m.scorecard_id ORDER BY m.code"
        ),
        "scorecard_actions": store.rows(
            "SELECT a.code, s.code AS scorecard_code, a.description, a.owner, "
            "a.due_on, a.status, a.evidence, a.actor, a.created_at "
            "FROM scorecard_actions a "
            "JOIN customer_scorecards s ON s.id = a.scorecard_id ORDER BY a.code"
        ),
    }


def warranty_sections(store: Store) -> dict[str, Any]:
    return {
        "warranty_claims": store.rows(
            "SELECT w.code, c.code AS customer_code, w.part_number, w.failure_mode, "
            "w.quantity_claimed, w.quantity_confirmed, w.claim_cost_cents, w.status, "
            "w.heat_code, w.reported_on, w.closed_on, w.resolution, w.actor, "
            "w.created_at FROM warranty_claims w "
            "JOIN customers c ON c.id = w.customer_id ORDER BY w.code"
        ),
    }


def containment_sections(store: Store) -> dict[str, Any]:
    return {
        "containment_plans": store.rows(
            "SELECT p.code, c.code AS customer_code, p.part_number, p.reason, "
            "p.status, p.started_on, p.review_on, p.exit_quantity, "
            "p.exit_defect_bp, p.exited_on, p.extension_reason, p.actor, "
            "p.created_at FROM containment_plans p "
            "JOIN customers c ON c.id = p.customer_id ORDER BY p.code"
        ),
        "containment_inspections": store.rows(
            "SELECT i.code, p.code AS plan_code, i.inspected_on, "
            "i.quantity_inspected, i.defects_found, i.escapes, i.inspector, "
            "i.actor, i.created_at FROM containment_inspections i "
            "JOIN containment_plans p ON p.id = i.plan_id ORDER BY i.code"
        ),
    }


def oee_sections(store: Store) -> dict[str, Any]:
    return {
        "shift_records": store.rows(
            "SELECT code, asset_code, shift_on, planned_minutes, "
            "ideal_cycle_seconds, total_count, good_count, actor, created_at "
            "FROM shift_records ORDER BY code"
        ),
        "downtime_events": store.rows(
            "SELECT code, asset_code, category, reason, started_at, ended_at, "
            "minutes, note, actor, created_at FROM downtime_events ORDER BY code"
        ),
    }


def lpa_scheduling_sections(store: Store) -> dict[str, Any]:
    return {
        "lpa_schedules": store.rows(
            "SELECT code, layer, area, frequency_days, auditor_role, next_due_on, "
            "last_completed_on, active, actor, created_at FROM lpa_schedules "
            "ORDER BY code"
        ),
        "lpa_questions": store.rows(
            "SELECT code, layer, area, question, active, actor, created_at "
            "FROM lpa_questions ORDER BY code"
        ),
        "lpa_completions": store.rows(
            "SELECT c.code, s.code AS schedule_code, c.check_code, c.completed_on, "
            "c.due_on, c.on_time, c.actor, c.created_at FROM lpa_completions c "
            "JOIN lpa_schedules s ON s.id = c.schedule_id ORDER BY c.code"
        ),
    }


def heat_treatment_sections(store: Store) -> dict[str, Any]:
    return {
        "ht_qualifications": store.rows(
            "SELECT code, asset_code, cycle_type, status, qualified_on, expires_on, "
            "setpoint_c, tolerance_c, actor, created_at FROM ht_qualifications "
            "ORDER BY code"
        ),
        "ht_surveys": store.rows(
            "SELECT s.code, q.code AS qualification_code, s.survey_kind, "
            "s.surveyed_on, s.setpoint_c, s.measured_min_c, s.measured_max_c, "
            "s.result, s.surveyor, s.actor, s.created_at FROM ht_surveys s "
            "JOIN ht_qualifications q ON q.id = s.qualification_id ORDER BY s.code"
        ),
    }


def refractory_sections(store: Store) -> dict[str, Any]:
    return {
        "lining_campaigns": store.rows(
            "SELECT code, asset_kind, asset_code, material, installed_on, "
            "ended_on, rated_heats, heats_at_install, min_thickness_mm, "
            "initial_thickness_mm, status, end_reason, install_cost_cents, "
            "actor, created_at FROM lining_campaigns ORDER BY code"
        ),
        "lining_wear_checks": store.rows(
            "SELECT w.code, c.code AS campaign_code, w.zone, w.checked_on, "
            "w.thickness_mm, w.heats_at_check, w.inspector, w.note, "
            "w.actor, w.created_at FROM lining_wear_checks w "
            "JOIN lining_campaigns c ON c.id = w.campaign_id ORDER BY w.code"
        ),
        "lining_patches": store.rows(
            "SELECT p.code, c.code AS campaign_code, p.patch_kind, "
            "p.patched_on, p.zone, p.material_kg, p.life_extension_heats, "
            "p.cost_cents, p.note, p.actor, p.created_at "
            "FROM lining_patches p "
            "JOIN lining_campaigns c ON c.id = p.campaign_id ORDER BY p.code"
        ),
    }


def validation_sections(store: Store) -> dict[str, Any]:
    return {
        "validation_protocols": store.rows(
            "SELECT code, process_name, validation_kind, part_number, "
            "asset_code, status, approved_on, expires_on, approver, "
            "supersedes_code, actor, created_at FROM validation_protocols "
            "ORDER BY code"
        ),
        "validation_criteria": store.rows(
            "SELECT c.code, p.code AS protocol_code, c.criterion_name, "
            "c.criterion_kind, c.limit_low, c.limit_high, c.unit, "
            "c.actor, c.created_at FROM validation_criteria c "
            "JOIN validation_protocols p ON p.id = c.protocol_id ORDER BY c.code"
        ),
        "validation_runs": store.rows(
            "SELECT r.code, p.code AS protocol_code, r.run_on, r.operator, "
            "r.result, r.note, r.actor, r.created_at FROM validation_runs r "
            "JOIN validation_protocols p ON p.id = r.protocol_id ORDER BY r.code"
        ),
        "validation_measurements": store.rows(
            "SELECT m.code, r.code AS run_code, m.criterion_name, "
            "m.measured_value, m.passed, m.actor, m.created_at "
            "FROM validation_measurements m "
            "JOIN validation_runs r ON r.id = m.run_id ORDER BY m.code"
        ),
    }


def handover_sections(store: Store) -> dict[str, Any]:
    return {
        "shift_handovers": store.rows(
            "SELECT code, shift_on, outgoing_shift, incoming_shift, "
            "outgoing_lead, incoming_lead, status, acknowledged_on, "
            "closed_on, actor, created_at FROM shift_handovers ORDER BY code"
        ),
        "handover_items": store.rows(
            "SELECT i.code, h.code AS handover_code, i.area, i.severity, "
            "i.title, i.detail, i.status, i.carried_to_code, i.resolution, "
            "i.actor, i.created_at FROM handover_items i "
            "JOIN shift_handovers h ON h.id = i.handover_id ORDER BY i.code"
        ),
    }


def carbon_sections(store: Store) -> dict[str, Any]:
    return {
        "emission_factors": store.rows(
            "SELECT code, asset_kind, source_kind, factor_g_per_kwh, "
            "effective_from, note, actor, created_at FROM emission_factors "
            "ORDER BY code"
        ),
        "carbon_targets": store.rows(
            "SELECT code, period, target_kg_per_tonne, note, actor, "
            "created_at FROM carbon_targets ORDER BY code"
        ),
    }
