"""Bundle import for the quality-system sections. Recorded state is
restored by business code: a superseded revision stays superseded, a
quarantined instrument stays quarantined, and no approval or expiry
effect is re-applied on import."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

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
