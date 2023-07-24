"""Bundle export for the quality-system sections: engineering change
control, warehouse, calibration, supplier quality, training, document
control and environment. Business codes only, never row ids."""

from typing import Any

from meltmark.store import Store


def engineering_sections(store: Store) -> dict[str, Any]:
    return {
        "part_revisions": store.rows(
            "SELECT code, part_number, revision, description, status, effective_from, "
            "effective_to, serial_cut_in, superseded_by, actor, created_at "
            "FROM part_revisions ORDER BY code"
        ),
        "engineering_changes": store.rows(
            "SELECT code, kind, title, part_number, from_revision, to_revision, reason, "
            "status, requested_by, approved_by, decision_reason, effective_from, "
            "serial_cut_in, decided_at, implemented_at, actor, created_at "
            "FROM engineering_changes ORDER BY code"
        ),
        "change_impacts": store.rows(
            "SELECT i.code, c.code AS change_code, i.area, i.detail, i.disposition, "
            "i.owner, i.status, i.completed_by, i.completed_at, i.actor, i.created_at "
            "FROM change_impacts i JOIN engineering_changes c ON c.id = i.change_id "
            "ORDER BY i.code"
        ),
    }


def warehouse_sections(store: Store) -> dict[str, Any]:
    return {
        "warehouse_bins": store.rows(
            "SELECT code, zone, aisle, level, capacity_units, status, actor, created_at "
            "FROM warehouse_bins ORDER BY code"
        ),
        "finished_stock": store.rows(
            "SELECT s.code, l.code AS lot_code, s.part_number, s.revision, "
            "b.code AS bin_code, s.quantity, s.unit_cost_cents, s.status, "
            "s.received_on, s.actor, s.created_at FROM finished_stock s "
            "LEFT JOIN lots l ON l.id = s.lot_id "
            "JOIN warehouse_bins b ON b.id = s.bin_id ORDER BY s.code"
        ),
        "stock_movements": store.rows(
            "SELECT m.code, s.code AS stock_code, m.kind, m.quantity, m.from_bin, "
            "m.to_bin, m.shipment_code, m.notes, m.actor, m.created_at "
            "FROM stock_movements m JOIN finished_stock s ON s.id = m.stock_id "
            "ORDER BY m.id"
        ),
        "dispatch_staging": store.rows(
            "SELECT d.code, sh.code AS shipment_code, s.code AS stock_code, "
            "d.quantity, d.status, d.staged_on, d.dispatched_at, d.actor, d.created_at "
            "FROM dispatch_staging d JOIN shipments sh ON sh.id = d.shipment_id "
            "JOIN finished_stock s ON s.id = d.stock_id ORDER BY d.code"
        ),
    }


def calibration_sections(store: Store) -> dict[str, Any]:
    return {
        "instruments": store.rows(
            "SELECT code, name, kind, serial, location, unit, tolerance_milli, "
            "interval_days, status, last_calibrated_on, next_due_on, actor, created_at "
            "FROM instruments ORDER BY code"
        ),
        "calibrations": store.rows(
            "SELECT c.code, i.code AS instrument_code, c.calibrated_on, c.due_on, "
            "c.reference_milli, c.as_found_milli, c.as_left_milli, c.verdict, "
            "c.provider, c.certificate, c.notes, c.actor, c.created_at "
            "FROM calibrations c JOIN instruments i ON i.id = c.instrument_id "
            "ORDER BY c.code"
        ),
    }


def supplier_quality_sections(store: Store) -> dict[str, Any]:
    return {
        "supplier_audits": store.rows(
            "SELECT a.code, s.code AS supplier_code, a.audited_on, a.auditor, "
            "a.score_bp, a.result, a.findings, a.next_due_on, a.actor, a.created_at "
            "FROM supplier_audits a JOIN suppliers s ON s.id = a.supplier_id ORDER BY a.code"
        ),
        "supplier_approvals": store.rows(
            "SELECT a.code, s.code AS supplier_code, a.scope, a.status, a.approved_on, "
            "a.expires_on, a.approved_by, a.reason, a.actor, a.created_at "
            "FROM supplier_approvals a JOIN suppliers s ON s.id = a.supplier_id ORDER BY a.code"
        ),
        "supplier_corrective_actions": store.rows(
            "SELECT a.code, s.code AS supplier_code, a.title, a.issue, a.status, "
            "a.opened_on, a.due_on, a.owner, a.containment, a.root_cause, a.action, "
            "a.verification, a.closed_on, a.actor, a.created_at "
            "FROM supplier_corrective_actions a JOIN suppliers s ON s.id = a.supplier_id "
            "ORDER BY a.code"
        ),
    }


def training_sections(store: Store) -> dict[str, Any]:
    return {
        "training_courses": store.rows(
            "SELECT code, title, skill, validity_days, provider, status, actor, created_at "
            "FROM training_courses ORDER BY code"
        ),
        "training_records": store.rows(
            "SELECT r.code, e.code AS employee_code, c.code AS course_code, "
            "r.completed_on, r.expires_on, r.result, r.score_bp, r.trainer, "
            "r.actor, r.created_at FROM training_records r "
            "JOIN employees e ON e.id = r.employee_id "
            "JOIN training_courses c ON c.id = r.course_id ORDER BY r.code"
        ),
        "competency_requirements": store.rows(
            "SELECT r.code, r.operation, c.code AS course_code, r.status, "
            "r.actor, r.created_at FROM competency_requirements r "
            "JOIN training_courses c ON c.id = r.course_id ORDER BY r.code"
        ),
    }


def document_sections(store: Store) -> dict[str, Any]:
    return {
        "controlled_documents": store.rows(
            "SELECT code, document_number, revision, title, kind, status, owner, "
            "effective_from, review_due_on, actor, created_at "
            "FROM controlled_documents ORDER BY code"
        ),
        "document_approvals": store.rows(
            "SELECT a.code, d.code AS document_code, a.approver, a.decision, "
            "a.decided_on, a.notes, a.actor, a.created_at FROM document_approvals a "
            "JOIN controlled_documents d ON d.id = a.document_id ORDER BY a.code"
        ),
        "document_links": store.rows(
            "SELECT l.code, d.code AS document_code, l.link_kind, l.link_ref, "
            "l.actor, l.created_at FROM document_links l "
            "JOIN controlled_documents d ON d.id = l.document_id ORDER BY l.code"
        ),
        "document_usage": store.rows(
            "SELECT u.code, d.code AS document_code, u.used_by, u.used_on, "
            "u.context, u.actor, u.created_at FROM document_usage u "
            "JOIN controlled_documents d ON d.id = u.document_id ORDER BY u.code"
        ),
    }


def environment_sections(store: Store) -> dict[str, Any]:
    return {
        "waste_records": store.rows(
            "SELECT code, stream, quantity_g, disposal_method, disposal_cost_cents, "
            "contractor, manifest_ref, recorded_on, actor, created_at "
            "FROM waste_records ORDER BY code"
        ),
        "utility_readings": store.rows(
            "SELECT code, utility, quantity_milli, unit, period_start, period_end, "
            "cost_cents, meter, actor, created_at FROM utility_readings ORDER BY code"
        ),
        "environmental_targets": store.rows(
            "SELECT code, metric, limit_milli, unit, period, actor, created_at "
            "FROM environmental_targets ORDER BY code"
        ),
    }


def recall_sections(store: Store) -> dict[str, Any]:
    return {
        "recall_drills": store.rows(
            "SELECT code, scope_kind, scope_ref, status, started_at, completed_at, "
            "affected_customers, quantity_shipped, quantity_stocked, "
            "quantity_unaccounted, findings, actor, created_at "
            "FROM recall_drills ORDER BY code"
        ),
    }


def fmea_sections(store: Store) -> dict[str, Any]:
    return {
        "fmea_studies": store.rows(
            "SELECT code, part_number, revision, title, status, owner, approved_by, "
            "approved_on, actor, created_at FROM fmea_studies ORDER BY code"
        ),
        "fmea_items": store.rows(
            "SELECT i.code, s.code AS study_code, i.process_step, i.failure_mode, "
            "i.effect, i.cause, i.prevention_control, i.detection_control, "
            "i.severity, i.occurrence, i.detection, i.recommended_action, "
            "i.action_owner, i.action_due_on, i.action_status, "
            "i.revised_severity, i.revised_occurrence, i.revised_detection, "
            "i.actor, i.created_at FROM fmea_items i "
            "JOIN fmea_studies s ON s.id = i.study_id ORDER BY i.code"
        ),
        "control_plans": store.rows(
            "SELECT code, part_number, revision, title, status, owner, approved_by, "
            "approved_on, actor, created_at FROM control_plans ORDER BY code"
        ),
        "control_plan_lines": store.rows(
            "SELECT l.code, p.code AS plan_code, l.process_step, l.characteristic, "
            "l.specification, l.method, l.sample_size, l.frequency, l.reaction_plan, "
            "i.code AS fmea_item_code, l.actor, l.created_at "
            "FROM control_plan_lines l JOIN control_plans p ON p.id = l.plan_id "
            "LEFT JOIN fmea_items i ON i.id = l.fmea_item_id ORDER BY l.code"
        ),
    }


def packaging_sections(store: Store) -> dict[str, Any]:
    return {
        "pack_specs": store.rows(
            "SELECT code, part_number, customer_code, kind, units_per_pack, tare_g, "
            "max_gross_g, label_template, status, actor, created_at "
            "FROM pack_specs ORDER BY code"
        ),
        "packed_units": store.rows(
            "SELECT u.code, s.code AS spec_code, l.code AS lot_code, u.quantity, "
            "u.gross_g, u.label_serial, u.status, u.packed_on, u.shipment_code, "
            "u.actor, u.created_at FROM packed_units u "
            "JOIN pack_specs s ON s.id = u.spec_id "
            "LEFT JOIN lots l ON l.id = u.lot_id ORDER BY u.code"
        ),
        "label_checks": store.rows(
            "SELECT c.code, u.code AS packed_unit_code, c.result, c.scanned_serial, "
            "c.checked_by, c.checked_on, c.notes, c.actor, c.created_at "
            "FROM label_checks c JOIN packed_units u ON u.id = c.packed_unit_id "
            "ORDER BY c.code"
        ),
    }


def internal_audit_sections(store: Store) -> dict[str, Any]:
    return {
        "internal_audits": store.rows(
            "SELECT code, area, title, auditor, auditee, scheduled_on, "
            "completed_on, status, scope, actor, created_at "
            "FROM internal_audits ORDER BY code"
        ),
        "audit_findings": store.rows(
            "SELECT f.code, a.code AS audit_code, f.grade, f.clause, "
            "f.description, f.evidence, f.action, f.owner, f.due_on, f.status, "
            "f.verified_by, f.verified_on, f.actor, f.created_at "
            "FROM audit_findings f JOIN internal_audits a ON a.id = f.audit_id "
            "ORDER BY f.code"
        ),
    }


def msa_sections(store: Store) -> dict[str, Any]:
    return {
        "msa_studies": store.rows(
            "SELECT code, instrument_code, characteristic, kind, "
            "tolerance_milli, unit, studied_on, status, verdict, grr_bp, "
            "actor, created_at FROM msa_studies ORDER BY code"
        ),
        "msa_readings": store.rows(
            "SELECT r.code, s.code AS study_code, r.part_ref, r.operator, "
            "r.trial, r.reading_milli, r.actor, r.created_at "
            "FROM msa_readings r JOIN msa_studies s ON s.id = r.study_id "
            "ORDER BY r.code"
        ),
    }


def ppap_sections(store: Store) -> dict[str, Any]:
    return {
        "ppap_submissions": store.rows(
            "SELECT code, part_number, revision, customer_code, level, reason, "
            "submitted_on, disposition, disposition_by, disposition_on, "
            "interim_until, notes, actor, created_at "
            "FROM ppap_submissions ORDER BY code"
        ),
        "ppap_elements": store.rows(
            "SELECT e.code, s.code AS submission_code, e.element, e.status, "
            "e.reference, e.notes, e.actor, e.created_at "
            "FROM ppap_elements e "
            "JOIN ppap_submissions s ON s.id = e.submission_id ORDER BY e.code"
        ),
    }


def complaint_sections(store: Store) -> dict[str, Any]:
    return {
        "customer_complaints": store.rows(
            "SELECT code, customer_code, part_number, lot_code, source, "
            "severity, title, description, quantity, received_on, "
            "response_due_on, status, owner, containment, root_cause, "
            "corrective_action, verification, closed_on, actor, created_at "
            "FROM customer_complaints ORDER BY code"
        ),
    }


def lpa_sections(store: Store) -> dict[str, Any]:
    return {
        "lpa_checks": store.rows(
            "SELECT code, layer, area, auditor, checked_on, actor, created_at "
            "FROM lpa_checks ORDER BY code"
        ),
        "lpa_items": store.rows(
            "SELECT i.code, c.code AS check_code, i.question, i.result, "
            "i.correction, i.actor, i.created_at FROM lpa_items i "
            "JOIN lpa_checks c ON c.id = i.check_id ORDER BY i.code"
        ),
    }
