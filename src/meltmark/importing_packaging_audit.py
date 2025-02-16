"""Bundle import for packaging and internal-audit sections: pack
specifications, packed units and label checks, plus internal
audits with findings. Recorded state restores as recorded."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, recorded_section

PACKAGING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "pack_specs",
        "pack_spec",
        (
            _CODE,
            _PART,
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
