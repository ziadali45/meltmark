"""Bundle import for checklist and approval sections: dust-collector
and forklift inspections, measurement-system studies and PPAP
submissions, restored by business code. Recorded verdicts and
dispositions restore as recorded."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, coded_section, event_section, recorded_section

DUST_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "dust_inspections",
        "dust_inspection",
        (
            ("unit", "text"),
            ("area", "text0"),
            ("inspected_on", "text"),
            ("differential_pressure_pa", "int"),
            ("inlet_temp_c", "opt_int"),
            ("status", "member", specs.DUST_STATUSES, "open"),
            ("verdict", "opt_member", specs.COLLECTOR_VERDICTS),
        ),
    ),
    event_section(
        "dust_findings",
        "dust_finding",
        (
            ("inspection_id", "ref", "dust_inspection", "inspection_code"),
            ("component", "member", specs.COLLECTOR_COMPONENTS, None),
            ("condition", "member", specs.COLLECTOR_CONDITIONS, None),
            ("note", "text0"),
        ),
    ),
)


FORKLIFT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "forklift_inspections",
        "forklift_inspection",
        (
            ("truck", "text"),
            ("operator", "text"),
            ("inspected_on", "text"),
            ("shift", "text0"),
            ("hour_meter", "opt_int"),
            ("status", "member", specs.FORKLIFT_STATUSES, "open"),
            ("verdict", "opt_member", specs.FORKLIFT_VERDICTS),
        ),
    ),
    event_section(
        "forklift_findings",
        "forklift_finding",
        (
            ("inspection_id", "ref", "forklift_inspection", "inspection_code"),
            ("component", "member", specs.FORKLIFT_COMPONENTS, None),
            ("condition", "member", specs.FORKLIFT_CONDITIONS, None),
            ("note", "text0"),
        ),
    ),
)

MSA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "msa_studies",
        "msa_study",
        (
            ("instrument_code", "text"),
            ("characteristic", "text"),
            ("kind", "member", specs.MSA_STUDY_KINDS, "gage_rr"),
            ("tolerance_milli", "int"),
            ("unit", "text0"),
            ("studied_on", "text"),
            ("status", "text0"),
            ("verdict", "text0"),
            ("grr_bp", "opt_int"),
        ),
    ),
    event_section(
        "msa_readings",
        "msa_reading",
        (
            ("study_id", "ref", "msa_study", "study_code"),
            ("part_ref", "text"),
            ("operator", "text"),
            ("trial", "int"),
            ("reading_milli", "int"),
        ),
    ),
)

PPAP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "ppap_submissions",
        "ppap_submission",
        (
            _PART,
            ("revision", "text0"),
            ("customer_code", "text"),
            ("level", "int"),
            ("reason", "text0"),
            ("submitted_on", "text0"),
            ("disposition", "member", specs.PPAP_STATUSES, "draft"),
            ("disposition_by", "text0"),
            ("disposition_on", "text0"),
            ("interim_until", "text0"),
        ),
    ),
    coded_section(
        "ppap_elements",
        "ppap_element",
        (
            ("submission_id", "ref", "ppap_submission", "submission_code"),
            ("element", "member", specs.PPAP_ELEMENTS, None),
            ("status", "text0"),
            ("reference", "text0"),
        ),
    ),
)

# First-article inspection: header with disposition, then the
# measured dimensions against nominal and tolerance.
FAI_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "first_article_inspections",
        "first_article_inspection",
        (
            ("part_number", "text"),
            ("tooling_id", "opt_ref", "tooling", "tooling_code"),
            ("reason", "member", specs.FAI_REASONS, None),
            ("disposition", "member", specs.FAI_DISPOSITIONS, "open"),
            ("disposition_by", "text0"),
            ("disposition_on", "opt_text"),
            ("notes", "text0"),
        ),
    ),
    event_section(
        "fai_dimensions",
        "fai_dimension",
        (
            ("fai_id", "ref", "first_article_inspection", "fai_code"),
            (
                "characteristic_id",
                "opt_ref",
                "special_characteristic",
                "characteristic_code",
            ),
            ("name", "text"),
            ("nominal_um", "int"),
            ("tolerance_um", "int"),
            ("measured_um", "opt_int"),
        ),
    ),
)

# Customer complaints with containment and corrective action,
# and layered process audit checks with item results.
COMPLAINT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "customer_complaints",
        "customer_complaint",
        (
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
        ),
    ),
)

LPA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "lpa_checks",
        "lpa_check",
        (
            ("layer", "member", specs.LPA_LAYERS, None),
            ("area", "member", specs.AUDIT_AREAS, None),
            ("auditor", "text"),
            ("checked_on", "text"),
        ),
    ),
    event_section(
        "lpa_items",
        "lpa_item",
        (
            ("check_id", "ref", "lpa_check", "check_code"),
            ("question", "text"),
            ("result", "member", specs.LPA_RESULTS, None),
            ("correction", "text0"),
        ),
    ),
)

# Corrective action: supplier cost claims and 8D reports with
# their disciplines; settlements restore as recorded.
CLAIM_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "supplier_claims",
        "supplier_claim",
        (
            ("supplier_id", "ref", "supplier", "supplier_code"),
            ("category", "member", specs.CLAIM_CATEGORIES, None),
            ("description", "text"),
            ("claimed_cents", "int"),
            ("recovered_cents", "opt_int"),
            ("status", "member", specs.CLAIM_STATUSES, "draft"),
            ("opened_on", "text"),
            ("submitted_on", "opt_text"),
            ("settled_on", "opt_text"),
            ("reference", "text0"),
        ),
    ),
)

EIGHT_D_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "eight_d_reports",
        "eight_d_report",
        (
            ("title", "text"),
            ("customer_code", "text0"),
            ("part_number", "text0"),
            ("status", "member", specs.EIGHT_D_STATUSES, "open"),
            ("opened_on", "text"),
            ("due_on", "opt_text"),
            ("closed_on", "opt_text"),
        ),
    ),
    event_section(
        "eight_d_disciplines",
        "eight_d_discipline",
        (
            ("report_id", "ref", "eight_d_report", "report_code"),
            ("discipline", "member", specs.EIGHT_D_DISCIPLINES, None),
            ("owner", "text0"),
            ("due_on", "opt_text"),
            ("status", "member", specs.DISCIPLINE_STATUSES, "pending"),
            ("evidence", "text0"),
            ("completed_on", "opt_text"),
        ),
    ),
)

# Warranty claims and containment plans with their inspection
# lots holding suspect stock at the customer.
WARRANTY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "warranty_claims",
        "warranty_claim",
        (
            ("customer_id", "ref", "customer", "customer_code"),
            _PART,
            ("failure_mode", "member", specs.FAILURE_MODES, None),
            ("quantity_claimed", "int"),
            ("quantity_confirmed", "int0"),
            ("claim_cost_cents", "int0"),
            ("status", "member", specs.WARRANTY_STATUSES, "open"),
            ("heat_code", "text0"),
            ("reported_on", "text"),
            ("closed_on", "opt_text"),
            ("resolution", "text0"),
        ),
    ),
)

CONTAINMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "containment_plans",
        "containment_plan",
        (
            ("customer_id", "ref", "customer", "customer_code"),
            _PART,
            ("reason", "member", specs.CONTAINMENT_REASONS, None),
            ("status", "member", specs.CONTAINMENT_STATUSES, "active"),
            ("started_on", "text"),
            ("review_on", "opt_text"),
            ("exit_quantity", "int"),
            ("exit_defect_bp", "int0"),
            ("exited_on", "opt_text"),
            ("extension_reason", "text0"),
        ),
    ),
    event_section(
        "containment_inspections",
        "containment_inspection",
        (
            ("plan_id", "ref", "containment_plan", "plan_code"),
            ("inspected_on", "text"),
            ("quantity_inspected", "int"),
            ("defects_found", "int0"),
            ("escapes", "int0"),
            ("inspector", "text0"),
        ),
    ),
)

# Inspection control: sampling severity switching state with
# outcomes, and deviation requests against customer requirements.
SWITCHING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "inspection_switching",
        "inspection_switching",
        (
            ("plan_id", "ref", "inspection_plan", "plan_code"),
            ("severity", "member", specs.SWITCHING_SEVERITIES, "normal"),
            ("consecutive_accepts", "int"),
            ("recent_outcomes", "text0"),
            ("updated_on", "text"),
            _ACTOR,
        ),
        audit_field="plan_code",
    ),
    event_section(
        "switching_outcomes",
        "switching_outcome",
        (
            ("plan_id", "ref", "inspection_plan", "plan_code"),
            ("outcome", "member", ("accepted", "rejected"), None),
            ("severity_before", "member", specs.SWITCHING_SEVERITIES, "normal"),
            ("severity_after", "member", specs.SWITCHING_SEVERITIES, "normal"),
            ("recorded_on", "text"),
        ),
    ),
)

DEVIATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "deviation_requests",
        "deviation_request",
        (
            ("customer_id", "ref", "customer", "customer_code"),
            ("part_number", "text"),
            ("description", "text"),
            ("reason", "text0"),
            ("quantity_limit", "int"),
            ("quantity_used", "int"),
            ("status", "member", specs.DEVIATION_STATUSES, "requested"),
            ("requested_on", "text"),
            ("decided_on", "opt_text"),
            ("decided_by", "text0"),
            ("expires_on", "opt_text"),
        ),
    ),
)

# Pack specifications, packed units and label checks, plus
# internal audits with findings.
PACKAGING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "pack_specs",
        "pack_spec",
        (
            _PART,
            ("customer_code", "text0"),
            ("kind", "member", specs.PACKAGE_KINDS, None),
            ("units_per_pack", "int"),
            ("tare_g", "int0"),
            ("max_gross_g", "int0"),
            ("label_template", "text0"),
            ("status", "text0"),
        ),
    ),
    event_section(
        "packed_units",
        "packed_unit",
        (
            ("spec_id", "ref", "pack_spec", "spec_code"),
            ("lot_id", "opt_ref", "lot", "lot_code"),
            ("quantity", "int"),
            ("gross_g", "int0"),
            ("label_serial", "text"),
            ("status", "member", specs.PACK_STATUSES, "open"),
            ("packed_on", "text"),
            ("shipment_code", "text0"),
        ),
    ),
    coded_section(
        "label_checks",
        "label_check",
        (
            ("packed_unit_id", "ref", "packed_unit", "packed_unit_code"),
            ("result", "member", specs.LABEL_RESULTS, None),
            ("scanned_serial", "text0"),
            ("checked_by", "text0"),
            ("checked_on", "text"),
        ),
    ),
)

INTERNAL_AUDIT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "internal_audits",
        "internal_audit",
        (
            ("area", "member", specs.AUDIT_AREAS, None),
            ("title", "text"),
            ("auditor", "text"),
            ("auditee", "text0"),
            ("scheduled_on", "text"),
            ("completed_on", "text0"),
            ("status", "member", specs.AUDIT_STATUSES, "scheduled"),
            ("scope", "text0"),
        ),
    ),
    event_section(
        "audit_findings",
        "audit_finding",
        (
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
        ),
    ),
)
