"""Bundle import for late plant registers, restored by
business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

PATTERN_RACK_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "pattern_racks",
        "pattern_rack",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.RACK_STATUSES, "open"),
            ("capacity", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "pattern_inspections",
        "pattern_inspection",
        (
            _CODE,
            ("rack_id", "ref", "pattern_rack", "rack_code"),
            ("pattern_code", "text"),
            ("inspected_on", "text"),
            ("condition", "member", specs.PATTERN_CONDITIONS, None),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "pattern_repairs",
        "pattern_repair",
        (
            _CODE,
            ("rack_id", "ref", "pattern_rack", "rack_code"),
            ("pattern_code", "text"),
            ("opened_on", "text"),
            ("status", "member", specs.PATTERN_REPAIR_STATUSES, "open"),
            ("cost_cents", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "pattern_loans",
        "pattern_loan",
        (
            _CODE,
            ("rack_id", "ref", "pattern_rack", "rack_code"),
            ("pattern_code", "text"),
            ("borrower", "text"),
            ("loaned_on", "text"),
            ("due_on", "text"),
            ("returned_on", "text"),
            ("status", "member", specs.PATTERN_LOAN_STATUSES, "out"),
            _ACTOR,
        ),
    ),
)

TIP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "thermocouple_tips",
        "thermocouple_tip",
        (
            _CODE,
            ("tip_type", "member", specs.TIP_TYPES, None),
            ("batch", "text0"),
            ("cost_cents", "int0"),
            ("status", "member", specs.TIP_STATUSES, "in_stock"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "tip_readings",
        "tip_reading",
        (
            _CODE,
            ("tip_id", "ref", "thermocouple_tip", "tip_code"),
            ("heat_code", "text"),
            ("reading_c", "int"),
            ("verdict", "member", specs.TIP_VERDICTS, None),
            ("read_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

ROD_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "stopper_rods",
        "stopper_rod",
        (
            _CODE,
            ("material", "member", specs.ROD_MATERIALS, None),
            ("rated_heats", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.ROD_STATUSES, "in_stock"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "rod_heats",
        "rod_heat",
        (
            _CODE,
            ("rod_id", "ref", "stopper_rod", "rod_code"),
            ("heat_code", "text"),
            ("verdict", "member", specs.ROD_VERDICTS, None),
            ("used_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

PPE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "ppe_items",
        "ppe_item",
        (
            _CODE,
            ("kind", "member", specs.PPE_KINDS, None),
            ("size", "text0"),
            ("replacement_days", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.PPE_STATUSES, "in_stock"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "ppe_issues",
        "ppe_issue",
        (
            _CODE,
            ("item_id", "ref", "ppe_item", "item_code"),
            ("employee_code", "text"),
            ("issued_on", "text"),
            ("returned_on", "opt_text"),
            ("condition", "member", specs.PPE_CONDITIONS, "good"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

SLING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lifting_slings",
        "lifting_sling",
        (
            _CODE,
            ("kind", "member", specs.SLING_KINDS, None),
            ("rated_kg", "int"),
            ("legs", "int"),
            ("exam_interval_days", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.SLING_STATUSES, "in_service"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "sling_exams",
        "sling_exam",
        (
            _CODE,
            ("sling_id", "ref", "lifting_sling", "sling_code"),
            ("result", "member", specs.SLING_RESULTS, None),
            ("examined_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

FLASK_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "moulding_flasks",
        "moulding_flask",
        (
            _CODE,
            ("material", "member", specs.FLASK_MATERIALS, None),
            ("length_mm", "int"),
            ("width_mm", "int"),
            ("depth_mm", "int"),
            ("rated_uses", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.FLASK_STATUSES, "spare"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "flask_uses",
        "flask_uses",
        (
            _CODE,
            ("flask_id", "ref", "moulding_flask", "flask_code"),
            ("mould_code", "text"),
            ("uses", "int"),
            ("used_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "flask_events",
        "flask_event",
        (
            _CODE,
            ("flask_id", "ref", "moulding_flask", "flask_code"),
            ("event", "member", specs.FLASK_EVENTS, None),
            ("cost_cents", "int0"),
            ("event_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

FILTER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "ceramic_filters",
        "ceramic_filter",
        (
            _CODE,
            ("material", "member", specs.FILTER_MATERIALS, None),
            ("pore_ppi", "int"),
            ("size_mm", "int"),
            ("batch", "text0"),
            ("cost_cents", "int0"),
            ("status", "member", specs.FILTER_STATUSES, "in_stock"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "filter_uses",
        "filter_use",
        (
            _CODE,
            ("filter_id", "ref", "ceramic_filter", "filter_code"),
            ("heat_code", "text"),
            ("metal_kg", "int"),
            ("verdict", "member", specs.FILTER_VERDICTS, None),
            ("used_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

THERMOGRAPHY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "thermography_surveys",
        "thermography_survey",
        (
            _CODE,
            ("asset_code", "text"),
            ("asset_kind", "member", specs.THERMOGRAPHY_ASSETS, None),
            ("ambient_tenth_c", "int"),
            ("surveyed_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "thermography_hotspots",
        "thermography_hotspot",
        (
            _CODE,
            ("survey_id", "ref", "thermography_survey", "survey_code"),
            ("point", "text"),
            ("temperature_tenth_c", "int"),
            ("reference_tenth_c", "int"),
            ("load_bp", "int"),
            ("severity", "member", specs.HOTSPOT_SEVERITIES, None),
            ("resolved_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

BLADE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "saw_blades",
        "saw_blade",
        (
            _CODE,
            ("kind", "member", specs.BLADE_KINDS, None),
            ("diameter_mm", "int"),
            ("teeth", "int0"),
            ("rated_cuts", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.BLADE_STATUSES, "spare"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "blade_cuts",
        "blade_cuts",
        (
            _CODE,
            ("blade_id", "ref", "saw_blade", "blade_code"),
            ("part_code", "text"),
            ("cuts", "int"),
            ("material", "text0"),
            ("cut_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "blade_events",
        "blade_event",
        (
            _CODE,
            ("blade_id", "ref", "saw_blade", "blade_code"),
            ("event", "member", specs.BLADE_EVENTS, None),
            ("cost_cents", "int0"),
            ("event_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

VESSEL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "pressure_vessels",
        "pressure_vessel",
        (
            _CODE,
            ("location", "text"),
            ("kind", "member", specs.VESSEL_KINDS, None),
            ("design_pressure_kpa", "int"),
            ("nominal_thickness_milli_mm", "int"),
            ("minimum_thickness_milli_mm", "int"),
            ("commissioned_on", "text"),
            ("status", "member", specs.VESSEL_STATUSES, "in_service"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "vessel_readings",
        "vessel_reading",
        (
            _CODE,
            ("vessel_id", "ref", "pressure_vessel", "vessel_code"),
            ("point", "text0"),
            ("thickness_milli_mm", "int"),
            ("measured_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "vessel_examinations",
        "vessel_examination",
        (
            _CODE,
            ("vessel_id", "ref", "pressure_vessel", "vessel_code"),
            ("examination_kind", "member", specs.EXAMINATION_KINDS, None),
            ("result", "member", specs.EXAMINATION_RESULTS, None),
            ("cost_cents", "int0"),
            ("examined_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)
