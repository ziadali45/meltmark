"""Bundle import for the quality-system sections. Recorded state is
restored by business code: a superseded revision stays superseded, a
quarantined instrument stays quarantined, and no approval or expiry
effect is re-applied on import."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Field, Handler, recorded_section

# Approval tail shared by FMEA studies and control plans.
_APPROVAL_FIELDS: tuple[Field, ...] = (
    ("owner", "text0"),
    ("approved_by", "text0"),
    ("approved_on", "opt_text"),
    _ACTOR,
)

ENGINEERING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "part_revisions",
        "part_revision",
        (
            _CODE,
            ("part_number", "text"),
            ("revision", "text"),
            ("description", "text0"),
            ("status", "member", specs.REVISION_STATUSES, "draft"),
            ("effective_from", "opt_text"),
            ("effective_to", "opt_text"),
            ("serial_cut_in", "text0"),
            ("superseded_by", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "engineering_changes",
        "engineering_change",
        (
            _CODE,
            ("kind", "member", specs.CHANGE_KINDS, "request"),
            ("title", "text"),
            ("part_number", "text"),
            ("from_revision", "text0"),
            ("to_revision", "text"),
            ("reason", "text"),
            ("status", "member", specs.CHANGE_STATUSES, "draft"),
            ("requested_by", "text"),
            ("approved_by", "text0"),
            ("decision_reason", "text0"),
            ("effective_from", "opt_text"),
            ("serial_cut_in", "text0"),
            ("decided_at", "opt_text"),
            ("implemented_at", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "change_impacts",
        "change_impact",
        (
            _CODE,
            ("change_id", "ref", "engineering_change", "change_code"),
            ("area", "member", specs.IMPACT_AREAS, None),
            ("detail", "text"),
            ("disposition", "member", specs.IMPACT_DISPOSITIONS, "none"),
            ("owner", "text0"),
            ("status", "member", specs.IMPACT_STATUSES, "open"),
            ("completed_by", "text0"),
            ("completed_at", "opt_text"),
            _ACTOR,
        ),
    ),
)

WAREHOUSE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "warehouse_bins",
        "warehouse_bin",
        (
            _CODE,
            ("zone", "text0"),
            ("aisle", "text0"),
            ("level", "int0"),
            ("capacity_units", "int"),
            ("status", "member", specs.BIN_STATUSES, "active"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "finished_stock",
        "finished_stock",
        (
            _CODE,
            ("lot_id", "opt_ref", "lot", "lot_code"),
            ("part_number", "text"),
            ("revision", "text0"),
            ("bin_id", "ref", "warehouse_bin", "bin_code"),
            ("quantity", "int"),
            ("unit_cost_cents", "int0"),
            ("status", "member", specs.STOCK_STATUSES, "available"),
            ("received_on", "text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "stock_movements",
        "stock_movement",
        (
            _CODE,
            ("stock_id", "ref", "finished_stock", "stock_code"),
            ("kind", "member", specs.MOVEMENT_KINDS, None),
            ("quantity", "int"),
            ("from_bin", "text0"),
            ("to_bin", "text0"),
            ("shipment_code", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "dispatch_staging",
        "dispatch_staging",
        (
            _CODE,
            ("shipment_id", "ref", "shipment", "shipment_code"),
            ("stock_id", "ref", "finished_stock", "stock_code"),
            ("quantity", "int"),
            ("status", "member", specs.STAGING_STATUSES, "staged"),
            ("staged_on", "text"),
            ("dispatched_at", "opt_text"),
            _ACTOR,
        ),
    ),
)


CALIBRATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "instruments",
        "instrument",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.INSTRUMENT_KINDS, None),
            ("serial", "text0"),
            ("location", "text0"),
            ("unit", "text0"),
            ("tolerance_milli", "int"),
            ("interval_days", "int"),
            ("status", "member", specs.INSTRUMENT_STATUSES, "active"),
            ("last_calibrated_on", "opt_text"),
            ("next_due_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "calibrations",
        "calibration",
        (
            _CODE,
            ("instrument_id", "ref", "instrument", "instrument_code"),
            ("calibrated_on", "text"),
            ("due_on", "text"),
            ("reference_milli", "int"),
            ("as_found_milli", "int"),
            ("as_left_milli", "int"),
            ("verdict", "member", specs.CALIBRATION_VERDICTS, None),
            ("provider", "text0"),
            ("certificate", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

SUPPLIER_QUALITY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "supplier_audits",
        "supplier_audit",
        (
            _CODE,
            ("supplier_id", "ref", "supplier", "supplier_code"),
            ("audited_on", "text"),
            ("auditor", "text0"),
            ("score_bp", "int"),
            ("result", "member", specs.AUDIT_RESULTS, None),
            ("findings", "text0"),
            ("next_due_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "supplier_approvals",
        "supplier_approval",
        (
            _CODE,
            ("supplier_id", "ref", "supplier", "supplier_code"),
            ("scope", "member", specs.APPROVAL_SCOPES, "all"),
            ("status", "member", specs.APPROVAL_STATUSES, "approved"),
            ("approved_on", "text"),
            ("expires_on", "opt_text"),
            ("approved_by", "text0"),
            ("reason", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "supplier_corrective_actions",
        "supplier_corrective_action",
        (
            _CODE,
            ("supplier_id", "ref", "supplier", "supplier_code"),
            ("title", "text"),
            ("issue", "text"),
            ("status", "member", specs.CORRECTIVE_STATUSES, "open"),
            ("opened_on", "text"),
            ("due_on", "opt_text"),
            ("owner", "text0"),
            ("containment", "text0"),
            ("root_cause", "text0"),
            ("action", "text0"),
            ("verification", "text0"),
            ("closed_on", "opt_text"),
            _ACTOR,
        ),
    ),
)


TRAINING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "training_courses",
        "training_course",
        (
            _CODE,
            ("title", "text"),
            ("skill", "member", specs.SKILLS, None),
            ("validity_days", "int"),
            ("provider", "text0"),
            ("status", "member", specs.COURSE_STATUSES, "active"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "training_records",
        "training_record",
        (
            _CODE,
            ("employee_id", "ref", "employee", "employee_code"),
            ("course_id", "ref", "training_course", "course_code"),
            ("completed_on", "text"),
            ("expires_on", "opt_text"),
            ("result", "member", specs.TRAINING_RESULTS, "pass"),
            ("score_bp", "opt_int"),
            ("trainer", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "competency_requirements",
        "competency_requirement",
        (
            _CODE,
            ("operation", "member", specs.OPERATIONS, None),
            ("course_id", "ref", "training_course", "course_code"),
            ("status", "member", specs.COURSE_STATUSES, "active"),
            _ACTOR,
        ),
    ),
)

DOCUMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "controlled_documents",
        "controlled_document",
        (
            _CODE,
            ("document_number", "text"),
            ("revision", "text"),
            ("title", "text"),
            ("kind", "member", specs.DOCUMENT_KINDS, None),
            ("status", "member", specs.DOCUMENT_STATUSES, "draft"),
            ("owner", "text0"),
            ("effective_from", "opt_text"),
            ("review_due_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "document_approvals",
        "document_approval",
        (
            _CODE,
            ("document_id", "ref", "controlled_document", "document_code"),
            ("approver", "text"),
            ("decision", "member", specs.APPROVAL_DECISIONS, None),
            ("decided_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "document_links",
        "document_link",
        (
            _CODE,
            ("document_id", "ref", "controlled_document", "document_code"),
            ("link_kind", "member", specs.DOCUMENT_LINK_KINDS, None),
            ("link_ref", "text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "document_usage",
        "document_usage",
        (
            _CODE,
            ("document_id", "ref", "controlled_document", "document_code"),
            ("used_by", "text"),
            ("used_on", "text"),
            ("context", "text0"),
            _ACTOR,
        ),
    ),
)


ENVIRONMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "waste_records",
        "waste_record",
        (
            _CODE,
            ("stream", "member", specs.WASTE_STREAMS, None),
            ("quantity_g", "int"),
            ("disposal_method", "member", specs.DISPOSAL_METHODS, None),
            ("disposal_cost_cents", "int0"),
            ("contractor", "text0"),
            ("manifest_ref", "text0"),
            ("recorded_on", "text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "utility_readings",
        "utility_reading",
        (
            _CODE,
            ("utility", "member", specs.UTILITIES, None),
            ("quantity_milli", "int"),
            ("unit", "text"),
            ("period_start", "text"),
            ("period_end", "text"),
            ("cost_cents", "int0"),
            ("meter", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "environmental_targets",
        "environmental_target",
        (
            _CODE,
            ("metric", "text"),
            ("limit_milli", "int"),
            ("unit", "text0"),
            ("period", "text0"),
            _ACTOR,
        ),
    ),
)


RECALL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "recall_drills",
        "recall_drill",
        (
            _CODE,
            ("scope_kind", "member", specs.RECALL_SCOPES, None),
            ("scope_ref", "text"),
            ("status", "member", specs.RECALL_STATUSES, "open"),
            ("started_at", "text"),
            ("completed_at", "opt_text"),
            ("affected_customers", "int0"),
            ("quantity_shipped", "int0"),
            ("quantity_stocked", "int0"),
            ("quantity_unaccounted", "int0"),
            ("findings", "text0"),
            _ACTOR,
        ),
    ),
)


FMEA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "fmea_studies",
        "fmea_study",
        (
            _CODE,
            ("part_number", "text"),
            ("revision", "text0"),
            ("title", "text"),
            ("status", "member", specs.FMEA_STATUSES, "draft"),
            *_APPROVAL_FIELDS,
        ),
    ),
    recorded_section(
        "fmea_items",
        "fmea_item",
        (
            _CODE,
            ("study_id", "ref", "fmea_study", "study_code"),
            ("process_step", "text"),
            ("failure_mode", "text"),
            ("effect", "text"),
            ("cause", "text"),
            ("prevention_control", "text0"),
            ("detection_control", "text0"),
            ("severity", "int"),
            ("occurrence", "int"),
            ("detection", "int"),
            ("recommended_action", "text0"),
            ("action_owner", "text0"),
            ("action_due_on", "opt_text"),
            ("action_status", "text0"),
            ("revised_severity", "opt_int"),
            ("revised_occurrence", "opt_int"),
            ("revised_detection", "opt_int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "control_plans",
        "control_plan",
        (
            _CODE,
            ("part_number", "text"),
            ("revision", "text0"),
            ("title", "text"),
            ("status", "member", specs.CONTROL_PLAN_STATUSES, "draft"),
            *_APPROVAL_FIELDS,
        ),
    ),
    recorded_section(
        "control_plan_lines",
        "control_plan_line",
        (
            _CODE,
            ("plan_id", "ref", "control_plan", "plan_code"),
            ("process_step", "text"),
            ("characteristic", "text"),
            ("specification", "text"),
            ("method", "member", specs.CONTROL_METHODS, None),
            ("sample_size", "int"),
            ("frequency", "text0"),
            ("reaction_plan", "member", specs.REACTION_PLANS, "stop_and_contain"),
            ("fmea_item_id", "opt_ref", "fmea_item", "fmea_item_code"),
            _ACTOR,
        ),
    ),
)


PACKAGING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "pack_specs",
        "pack_spec",
        (
            _CODE,
            ("part_number", "text"),
            ("customer_code", "text0"),
            ("kind", "member", specs.PACKAGE_KINDS, None),
            ("units_per_pack", "int"),
            ("tare_g", "int0"),
            ("max_gross_g", "int0"),
            ("label_template", "text0"),
            ("status", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "packed_units",
        "packed_unit",
        (
            _CODE,
            ("spec_id", "ref", "pack_spec", "spec_code"),
            ("lot_id", "opt_ref", "lot", "lot_code"),
            ("quantity", "int"),
            ("gross_g", "int0"),
            ("label_serial", "text"),
            ("status", "member", specs.PACK_STATUSES, "open"),
            ("packed_on", "text"),
            ("shipment_code", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "label_checks",
        "label_check",
        (
            _CODE,
            ("packed_unit_id", "ref", "packed_unit", "packed_unit_code"),
            ("result", "member", specs.LABEL_RESULTS, None),
            ("scanned_serial", "text0"),
            ("checked_by", "text0"),
            ("checked_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)


INTERNAL_AUDIT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "internal_audits",
        "internal_audit",
        (
            _CODE,
            ("area", "member", specs.AUDIT_AREAS, None),
            ("title", "text"),
            ("auditor", "text"),
            ("auditee", "text0"),
            ("scheduled_on", "text"),
            ("completed_on", "text0"),
            ("status", "member", specs.AUDIT_STATUSES, "scheduled"),
            ("scope", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "audit_findings",
        "audit_finding",
        (
            _CODE,
            ("audit_id", "ref", "internal_audit", "audit_code"),
            ("grade", "member", specs.FINDING_GRADES, None),
            ("clause", "text0"),
            ("description", "text"),
            ("evidence", "text0"),
            ("action", "text0"),
            ("owner", "text0"),
            ("due_on", "text0"),
            ("status", "member", specs.FINDING_STATUSES, "open"),
            ("verified_by", "text0"),
            ("verified_on", "text0"),
            _ACTOR,
        ),
    ),
)


MSA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "msa_studies",
        "msa_study",
        (
            _CODE,
            ("instrument_code", "text"),
            ("characteristic", "text"),
            ("kind", "member", specs.MSA_STUDY_KINDS, "gage_rr"),
            ("tolerance_milli", "int"),
            ("unit", "text0"),
            ("studied_on", "text"),
            ("status", "text0"),
            ("verdict", "text0"),
            ("grr_bp", "opt_int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "msa_readings",
        "msa_reading",
        (
            _CODE,
            ("study_id", "ref", "msa_study", "study_code"),
            ("part_ref", "text"),
            ("operator", "text"),
            ("trial", "int"),
            ("reading_milli", "int"),
            _ACTOR,
        ),
    ),
)


PPAP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "ppap_submissions",
        "ppap_submission",
        (
            _CODE,
            ("part_number", "text"),
            ("revision", "text0"),
            ("customer_code", "text"),
            ("level", "int"),
            ("reason", "text0"),
            ("submitted_on", "text0"),
            ("disposition", "member", specs.PPAP_STATUSES, "draft"),
            ("disposition_by", "text0"),
            ("disposition_on", "text0"),
            ("interim_until", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "ppap_elements",
        "ppap_element",
        (
            _CODE,
            ("submission_id", "ref", "ppap_submission", "submission_code"),
            ("element", "member", specs.PPAP_ELEMENTS, None),
            ("status", "text0"),
            ("reference", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)


COMPLAINT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "customer_complaints",
        "customer_complaint",
        (
            _CODE,
            ("customer_code", "text"),
            ("part_number", "text0"),
            ("lot_code", "text0"),
            ("source", "member", specs.COMPLAINT_SOURCES, "customer"),
            ("severity", "member", specs.COMPLAINT_SEVERITIES, "major"),
            ("title", "text"),
            ("description", "text0"),
            ("quantity", "int"),
            ("received_on", "text"),
            ("response_due_on", "text0"),
            ("status", "member", specs.COMPLAINT_STATUSES, "open"),
            ("owner", "text0"),
            ("containment", "text0"),
            ("root_cause", "text0"),
            ("corrective_action", "text0"),
            ("verification", "text0"),
            ("closed_on", "text0"),
            _ACTOR,
        ),
    ),
)


LPA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lpa_checks",
        "lpa_check",
        (
            _CODE,
            ("layer", "member", specs.LPA_LAYERS, None),
            ("area", "member", specs.AUDIT_AREAS, None),
            ("auditor", "text"),
            ("checked_on", "text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "lpa_items",
        "lpa_item",
        (
            _CODE,
            ("check_id", "ref", "lpa_check", "check_code"),
            ("question", "text"),
            ("result", "member", specs.LPA_RESULTS, None),
            ("correction", "text0"),
            _ACTOR,
        ),
    ),
)
