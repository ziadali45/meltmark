"""Bundle export for sand, lab, crew, safety and returns sections, by
business code throughout so no row id reaches the bundle."""

from typing import Any

from meltmark.exporting_production import attach_children, grouped_children
from meltmark.store import Store


def sand_lab_sections(store: Store) -> dict[str, Any]:
    readings = store.rows(
        "SELECT r.id, r.code, h.code AS heat_code, r.sample_kind, r.taken_at, "
        "r.actor, r.notes, r.created_at FROM spectrometer_readings r "
        "JOIN heats h ON h.id = r.heat_id ORDER BY r.code"
    )
    elements = grouped_children(
        store,
        "SELECT reading_id, element, ppm FROM reading_elements ORDER BY reading_id, element",
        "reading_id",
    )
    attach_children(readings, elements, "elements")
    return {
        "sand_batches": store.rows(
            "SELECT code, name, kind, status, stock_g, cost_cents_per_kg, "
            "moisture_min_bp, moisture_max_bp, permeability_min, permeability_max, "
            "green_strength_min_dkpa, green_strength_max_dkpa, clay_min_bp, "
            "clay_max_bp, created_at FROM sand_batches ORDER BY code"
        ),
        "sand_tests": store.rows(
            "SELECT t.code, b.code AS batch_code, t.moisture_bp, t.permeability, "
            "t.green_strength_dkpa, t.clay_bp, t.verdict, t.tested_at, t.actor, "
            "t.notes, t.created_at FROM sand_tests t "
            "JOIN sand_batches b ON b.id = t.batch_id ORDER BY t.code"
        ),
        "sand_events": store.rows(
            "SELECT e.code, b.code AS batch_code, e.kind, e.mass_g, "
            "m.code AS mold_code, e.actor, e.notes, e.created_at FROM sand_events e "
            "JOIN sand_batches b ON b.id = e.batch_id "
            "LEFT JOIN molds m ON m.id = e.mold_id ORDER BY e.code"
        ),
        "mold_sand_consumption": store.rows(
            "SELECT m.code AS mold_code, b.code AS batch_code, c.mass_g, "
            "c.cost_milli_cents, c.test_code, c.actor, c.created_at "
            "FROM mold_sand_consumption c JOIN molds m ON m.id = c.mold_id "
            "JOIN sand_batches b ON b.id = c.batch_id ORDER BY m.code"
        ),
        "spectrometer_readings": readings,
        "heat_decisions": store.rows(
            "SELECT d.code, h.code AS heat_code, r.code AS reading_code, "
            "d.decision, d.reason, d.actor, d.created_at FROM heat_decisions d "
            "JOIN heats h ON h.id = d.heat_id "
            "LEFT JOIN spectrometer_readings r ON r.id = d.reading_id ORDER BY d.code"
        ),
        "correction_additions": store.rows(
            "SELECT c.code, h.code AS heat_code, c.element, c.grams, c.grade_bp, "
            "c.recovery_bp, c.predicted_ppm, c.actor, c.created_at "
            "FROM correction_additions c JOIN heats h ON h.id = c.heat_id ORDER BY c.code"
        ),
    }


def crew_sections(store: Store) -> dict[str, Any]:
    employees = store.rows(
        "SELECT id, code, name, role, rate_cents_per_minute, status, hired_on, "
        "created_at FROM employees ORDER BY code"
    )
    skills = grouped_children(
        store,
        "SELECT employee_id, skill, level, certified_until FROM employee_skills "
        "ORDER BY employee_id, skill",
        "employee_id",
    )
    attach_children(employees, skills, "skills")
    return {
        "employees": employees,
        "shifts": store.rows(
            "SELECT code, name, start_minute, end_minute, created_at FROM shifts ORDER BY code"
        ),
        "shift_rosters": store.rows(
            "SELECT r.code, e.code AS employee_code, s.code AS shift_code, "
            "r.work_date FROM shift_rosters r "
            "JOIN employees e ON e.id = r.employee_id "
            "JOIN shifts s ON s.id = r.shift_id ORDER BY r.code"
        ),
        "labour_bookings": store.rows(
            "SELECT b.code, e.code AS employee_code, b.target_kind, "
            "h.code AS heat_code, o.code AS order_code, w.code AS work_order_code, "
            "l.code AS lot_code, b.step, b.work_date, b.minutes, "
            "b.regular_minutes, b.overtime_minutes, b.rate_cents_per_minute, "
            "b.cost_milli_cents, b.actor, b.created_at FROM labour_bookings b "
            "JOIN employees e ON e.id = b.employee_id "
            "LEFT JOIN heats h ON h.id = b.heat_id "
            "LEFT JOIN orders o ON o.id = b.order_id "
            "LEFT JOIN work_orders w ON w.id = b.work_order_id "
            "LEFT JOIN lots l ON l.id = b.lot_id ORDER BY b.code"
        ),
    }


def safety_rma_sections(store: Store) -> dict[str, Any]:
    returns = store.rows(
        "SELECT r.id, r.code, c.code AS customer_code, s.code AS shipment_code, "
        "i.code AS invoice_code, r.status, r.reason_code, r.notes, "
        "r.received_at, r.actor, r.created_at FROM customer_returns r "
        "JOIN customers c ON c.id = r.customer_id "
        "JOIN shipments s ON s.id = r.shipment_id "
        "LEFT JOIN invoices i ON i.id = r.invoice_id ORDER BY r.code"
    )
    lines = grouped_children(
        store,
        "SELECT rl.return_id, l.code AS lot_code, rl.quantity, "
        "rl.received_quantity, rl.disposition, cn.code AS credit_note_code, "
        "rl.notes FROM return_lines rl "
        "JOIN shipment_lines sl ON sl.id = rl.shipment_line_id "
        "JOIN lots l ON l.id = sl.lot_id "
        "LEFT JOIN credit_notes cn ON cn.id = rl.credit_note_id "
        "ORDER BY rl.return_id, rl.id",
        "return_id",
    )
    attach_children(returns, lines, "lines")
    return {
        "incidents": store.rows(
            "SELECT code, kind, severity, occurred_at, location, description, "
            "employee_code, status, corrective_action, actor, closed_at, "
            "created_at FROM incidents ORDER BY code"
        ),
        "permits": store.rows(
            "SELECT code, name, kind, issuer, valid_from, expires_on, "
            "asset_kind, asset_code, status, created_at FROM permits ORDER BY code"
        ),
        "emissions_readings": store.rows(
            "SELECT e.code, p.code AS permit_code, e.pollutant, e.measured_milli, "
            "e.limit_milli, e.unit, e.verdict, e.taken_at, e.actor, e.created_at "
            "FROM emissions_readings e LEFT JOIN permits p ON p.id = e.permit_id "
            "ORDER BY e.code"
        ),
        "equipment_inspections": store.rows(
            "SELECT code, equipment_kind, equipment_code, due_on, inspected_on, "
            "result, inspector, notes, created_at FROM equipment_inspections "
            "ORDER BY code"
        ),
        "customer_returns": returns,
    }


def agreement_sections(store: Store) -> dict[str, Any]:
    return {
        "quality_agreements": store.rows(
            "SELECT a.code, c.code AS customer_code, a.part_number, a.title, "
            "a.status, a.effective_from, a.effective_to, a.review_due_on, "
            "a.owner, a.actor, a.created_at FROM quality_agreements a "
            "JOIN customers c ON c.id = a.customer_id ORDER BY a.code"
        ),
        "agreement_clauses": store.rows(
            "SELECT cl.code, a.code AS agreement_code, cl.clause_kind, "
            "cl.limit_value, cl.description, cl.actor, cl.created_at "
            "FROM agreement_clauses cl "
            "JOIN quality_agreements a ON a.id = cl.agreement_id ORDER BY cl.code"
        ),
        "agreement_reviews": store.rows(
            "SELECT r.code, a.code AS agreement_code, r.reviewed_on, r.reviewer, "
            "r.outcome, r.measured_ppm, r.notes, r.actor, r.created_at "
            "FROM agreement_reviews r "
            "JOIN quality_agreements a ON a.id = r.agreement_id ORDER BY r.code"
        ),
    }


def uncertainty_sections(store: Store) -> dict[str, Any]:
    return {
        "uncertainty_budgets": store.rows(
            "SELECT b.code, i.code AS instrument_code, b.measured_on, b.measurand, "
            "b.coverage_k, b.notes, b.actor, b.created_at "
            "FROM uncertainty_budgets b JOIN instruments i ON i.id = b.instrument_id "
            "ORDER BY b.code"
        ),
        "uncertainty_components": store.rows(
            "SELECT c.code, b.code AS budget_code, c.source, c.distribution, "
            "c.half_width_milli, c.basis, c.actor, c.created_at "
            "FROM uncertainty_components c "
            "JOIN uncertainty_budgets b ON b.id = c.budget_id ORDER BY c.code"
        ),
    }


def line_sections(store: Store) -> dict[str, Any]:
    return {
        "moulding_lines": store.rows(
            "SELECT code, name, status, shift_minutes, planned_downtime_minutes, "
            "actor, created_at FROM moulding_lines ORDER BY code"
        ),
        "line_stations": store.rows(
            "SELECT s.code, l.code AS line_code, s.sequence, s.station_kind, "
            "s.cycle_seconds, s.operators, s.parallel_units, s.actor, s.created_at "
            "FROM line_stations s JOIN moulding_lines l ON l.id = s.line_id "
            "ORDER BY s.code"
        ),
    }


def weld_sections(store: Store) -> dict[str, Any]:
    return {
        "weld_repairs": store.rows(
            "SELECT w.code, l.code AS lot_code, w.defect, w.procedure_code, "
            "w.welder, w.customer_approved, w.status, w.planned_on, "
            "w.welded_on, w.inspection_method, w.inspection_result, "
            "w.actor, w.created_at FROM weld_repairs w "
            "JOIN lots l ON l.id = w.lot_id ORDER BY w.code"
        ),
    }


def treatment_sections(store: Store) -> dict[str, Any]:
    return {
        "melt_treatments": store.rows(
            "SELECT t.code, h.code AS heat_code, t.kind, t.agent, "
            "t.addition_g, t.treated_at, t.fade_minutes, t.ladle, "
            "t.actor, t.created_at FROM melt_treatments t "
            "JOIN heats h ON h.id = t.heat_id ORDER BY t.code"
        ),
    }


def location_sections(store: Store) -> dict[str, Any]:
    return {
        "tooling_locations": store.rows(
            "SELECT l.code, t.code AS tooling_code, l.location, l.reason, "
            "l.moved_on, l.actor, l.created_at FROM tooling_locations l "
            "JOIN tooling t ON t.id = l.tooling_id ORDER BY l.code"
        ),
    }


def trial_sections(store: Store) -> dict[str, Any]:
    return {
        "sample_trials": store.rows(
            "SELECT t.code, c.code AS customer_code, t.part_number, "
            "a.code AS alloy_code, t.quantity_planned, t.quantity_poured, "
            "t.quantity_good, t.status, t.planned_on, t.poured_on, "
            "t.submitted_on, t.decided_on, t.findings, t.actor, t.created_at "
            "FROM sample_trials t JOIN customers c ON c.id = t.customer_id "
            "LEFT JOIN alloys a ON a.id = t.alloy_id ORDER BY t.code"
        ),
    }


def switching_sections(store: Store) -> dict[str, Any]:
    return {
        "inspection_switching": store.rows(
            "SELECT p.code AS plan_code, s.severity, "
            "s.consecutive_accepts, s.recent_outcomes, s.updated_on, "
            "s.actor, s.created_at FROM inspection_switching s "
            "JOIN inspection_plans p ON p.id = s.plan_id ORDER BY p.code"
        ),
        "switching_outcomes": store.rows(
            "SELECT o.code, p.code AS plan_code, o.outcome, "
            "o.severity_before, o.severity_after, o.recorded_on, "
            "o.actor, o.created_at FROM switching_outcomes o "
            "JOIN inspection_plans p ON p.id = o.plan_id ORDER BY o.code"
        ),
    }


def deviation_sections(store: Store) -> dict[str, Any]:
    return {
        "deviation_requests": store.rows(
            "SELECT d.code, c.code AS customer_code, d.part_number, "
            "d.description, d.reason, d.quantity_limit, d.quantity_used, "
            "d.status, d.requested_on, d.decided_on, d.decided_by, "
            "d.expires_on, d.actor, d.created_at FROM deviation_requests d "
            "JOIN customers c ON c.id = d.customer_id ORDER BY d.code"
        ),
    }


def claim_sections(store: Store) -> dict[str, Any]:
    return {
        "supplier_claims": store.rows(
            "SELECT c.code, s.code AS supplier_code, c.category, c.description, "
            "c.claimed_cents, c.recovered_cents, c.status, c.opened_on, "
            "c.submitted_on, c.settled_on, c.reference, c.actor, c.created_at "
            "FROM supplier_claims c JOIN suppliers s ON s.id = c.supplier_id "
            "ORDER BY c.code"
        ),
    }


def eight_d_sections(store: Store) -> dict[str, Any]:
    return {
        "eight_d_reports": store.rows(
            "SELECT code, title, customer_code, part_number, status, opened_on, "
            "due_on, closed_on, actor, created_at FROM eight_d_reports ORDER BY code"
        ),
        "eight_d_disciplines": store.rows(
            "SELECT d.code, r.code AS report_code, d.discipline, d.owner, "
            "d.due_on, d.status, d.evidence, d.completed_on, d.actor, "
            "d.created_at FROM eight_d_disciplines d "
            "JOIN eight_d_reports r ON r.id = d.report_id ORDER BY d.code"
        ),
    }


def fai_sections(store: Store) -> dict[str, Any]:
    return {
        "first_article_inspections": store.rows(
            "SELECT f.code, f.part_number, t.code AS tooling_code, f.reason, "
            "f.disposition, f.disposition_by, f.disposition_on, f.notes, "
            "f.actor, f.created_at FROM first_article_inspections f "
            "LEFT JOIN tooling t ON t.id = f.tooling_id ORDER BY f.code"
        ),
        "fai_dimensions": store.rows(
            "SELECT d.code, f.code AS fai_code, c.code AS characteristic_code, "
            "d.name, d.nominal_um, d.tolerance_um, d.measured_um, "
            "d.actor, d.created_at FROM fai_dimensions d "
            "JOIN first_article_inspections f ON f.id = d.fai_id "
            "LEFT JOIN special_characteristics c ON c.id = d.characteristic_id "
            "ORDER BY d.code"
        ),
    }


def requirement_sections(store: Store) -> dict[str, Any]:
    return {
        "customer_requirements": store.rows(
            "SELECT r.code, c.code AS customer_code, r.category, r.requirement, "
            "r.source_document, r.implementation, r.status, r.review_due_on, "
            "r.last_reviewed_on, r.actor, r.created_at "
            "FROM customer_requirements r JOIN customers c ON c.id = r.customer_id "
            "ORDER BY r.code"
        ),
    }


def characteristic_sections(store: Store) -> dict[str, Any]:
    return {
        "special_characteristics": store.rows(
            "SELECT code, part_number, name, class, control_method, "
            "reaction_plan, specification, source, status, actor, created_at "
            "FROM special_characteristics ORDER BY code"
        ),
    }


def supplier_ppap_sections(store: Store) -> dict[str, Any]:
    return {
        "supplier_ppap_links": store.rows(
            "SELECT l.code, s.code AS supplier_code, p.code AS submission_code, "
            "l.part_number, l.scope, l.status, l.due_on, l.approved_on, "
            "l.expires_on, l.reference, l.actor, l.created_at "
            "FROM supplier_ppap_links l JOIN suppliers s ON s.id = l.supplier_id "
            "LEFT JOIN ppap_submissions p ON p.id = l.submission_id ORDER BY l.code"
        ),
    }
