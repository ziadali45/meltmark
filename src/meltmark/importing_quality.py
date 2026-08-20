"""Bundle import for the quality-system sections. Recorded state is
restored by business code: a superseded revision stays superseded, a
quarantined instrument stays quarantined, and no approval or expiry
effect is re-applied on import."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import APPROVED_BY_FIELD as _APPROVED_BY
from meltmark.bundle_rows import APPROVED_ON_FIELD as _APPROVED_ON
from meltmark.bundle_rows import CLOSED_FIELD as _CLOSED
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import COMPLETED_AT_FIELD as _COMPLETED_AT
from meltmark.bundle_rows import DECISION_REASON_FIELD as _DECISION_REASON
from meltmark.bundle_rows import DESCRIPTION0_FIELD as _DESCRIPTION0
from meltmark.bundle_rows import EMPLOYEE_FIELD as _EMPLOYEE
from meltmark.bundle_rows import EXPIRES_FIELD as _EXPIRES
from meltmark.bundle_rows import INTERVAL_FIELD as _INTERVAL
from meltmark.bundle_rows import NEXT_DUE_FIELD as _NEXT_DUE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import OPT_LOT_FIELD as _OPT_LOT
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import RECEIVED_FIELD as _RECEIVED
from meltmark.bundle_rows import REVIEW_DUE_FIELD as _REVIEW_DUE
from meltmark.bundle_rows import SUPPLIER_FIELD as _SUPPLIER
from meltmark.bundle_rows import VERIFICATION_FIELD as _VERIFICATION
from meltmark.bundle_rows import Field, Handler, recorded_section

# Approval tail shared by FMEA studies and control plans.
_APPROVAL_FIELDS: tuple[Field, ...] = (
    ("owner", "text0"),
    _APPROVED_BY,
    _APPROVED_ON,
    _ACTOR,
)

ENGINEERING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "part_revisions",
        "part_revision",
        (
            _CODE,
            _PART,
            ("revision", "text"),
            _DESCRIPTION0,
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
            _PART,
            ("from_revision", "text0"),
            ("to_revision", "text"),
            ("reason", "text"),
            ("status", "member", specs.CHANGE_STATUSES, "draft"),
            ("requested_by", "text"),
            _APPROVED_BY,
            _DECISION_REASON,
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
            _COMPLETED_AT,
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
            _OPT_LOT,
            _PART,
            ("revision", "text0"),
            ("bin_id", "ref", "warehouse_bin", "bin_code"),
            ("quantity", "int"),
            ("unit_cost_cents", "int0"),
            ("status", "member", specs.STOCK_STATUSES, "available"),
            _RECEIVED,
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
            _INTERVAL,
            ("status", "member", specs.INSTRUMENT_STATUSES, "active"),
            ("last_calibrated_on", "opt_text"),
            _NEXT_DUE,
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
            _SUPPLIER,
            ("audited_on", "text"),
            ("auditor", "text0"),
            ("score_bp", "int"),
            ("result", "member", specs.AUDIT_RESULTS, None),
            ("findings", "text0"),
            _NEXT_DUE,
            _ACTOR,
        ),
    ),
    recorded_section(
        "supplier_approvals",
        "supplier_approval",
        (
            _CODE,
            _SUPPLIER,
            ("scope", "member", specs.APPROVAL_SCOPES, "all"),
            ("status", "member", specs.APPROVAL_STATUSES, "approved"),
            ("approved_on", "text"),
            _EXPIRES,
            _APPROVED_BY,
            ("reason", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "supplier_corrective_actions",
        "supplier_corrective_action",
        (
            _CODE,
            _SUPPLIER,
            ("title", "text"),
            ("issue", "text"),
            ("status", "member", specs.CORRECTIVE_STATUSES, "open"),
            ("opened_on", "text"),
            ("due_on", "opt_text"),
            ("owner", "text0"),
            ("containment", "text0"),
            ("root_cause", "text0"),
            ("action", "text0"),
            _VERIFICATION,
            _CLOSED,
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
            _EMPLOYEE,
            ("course_id", "ref", "training_course", "course_code"),
            ("completed_on", "text"),
            _EXPIRES,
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
            _REVIEW_DUE,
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
            _COMPLETED_AT,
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
            _PART,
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
            _PART,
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
