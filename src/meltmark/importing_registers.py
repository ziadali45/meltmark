"""Bundle import for late plant registers, restored by
business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import EXAMINED_FIELD as _EXAMINED
from meltmark.bundle_rows import INSPECTED_FIELD as _INSPECTED
from meltmark.bundle_rows import MEASURED_FIELD as _MEASURED
from meltmark.bundle_rows import SURVEYED_FIELD as _SURVEYED
from meltmark.bundle_rows import Handler, coded_section, recorded_section

PATTERN_RACK_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "pattern_racks",
        "pattern_rack",
        (
            ("name", "text"),
            ("status", "member", specs.RACK_STATUSES, "open"),
            ("capacity", "int"),
        ),
    ),
    coded_section(
        "pattern_inspections",
        "pattern_inspection",
        (
            ("rack_id", "ref", "pattern_rack", "rack_code"),
            ("pattern_code", "text"),
            _INSPECTED,
            ("condition", "member", specs.PATTERN_CONDITIONS, None),
        ),
    ),
    coded_section(
        "pattern_repairs",
        "pattern_repair",
        (
            ("rack_id", "ref", "pattern_rack", "rack_code"),
            ("pattern_code", "text"),
            ("opened_on", "text"),
            ("status", "member", specs.PATTERN_REPAIR_STATUSES, "open"),
            ("cost_cents", "int0"),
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
    coded_section(
        "thermocouple_tips",
        "thermocouple_tip",
        (
            ("tip_type", "member", specs.TIP_TYPES, None),
            ("batch", "text0"),
            ("cost_cents", "int0"),
            ("status", "member", specs.TIP_STATUSES, "in_stock"),
        ),
    ),
    coded_section(
        "tip_readings",
        "tip_reading",
        (
            ("tip_id", "ref", "thermocouple_tip", "tip_code"),
            ("heat_code", "text"),
            ("reading_c", "int"),
            ("verdict", "member", specs.TIP_VERDICTS, None),
            ("read_on", "text"),
        ),
    ),
)

ROD_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "stopper_rods",
        "stopper_rod",
        (
            ("material", "member", specs.ROD_MATERIALS, None),
            ("rated_heats", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.ROD_STATUSES, "in_stock"),
        ),
    ),
    coded_section(
        "rod_heats",
        "rod_heat",
        (
            ("rod_id", "ref", "stopper_rod", "rod_code"),
            ("heat_code", "text"),
            ("verdict", "member", specs.ROD_VERDICTS, None),
            ("used_on", "text"),
        ),
    ),
)

PPE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "ppe_items",
        "ppe_item",
        (
            ("kind", "member", specs.PPE_KINDS, None),
            ("size", "text0"),
            ("replacement_days", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.PPE_STATUSES, "in_stock"),
        ),
    ),
    coded_section(
        "ppe_issues",
        "ppe_issue",
        (
            ("item_id", "ref", "ppe_item", "item_code"),
            ("employee_code", "text"),
            ("issued_on", "text"),
            ("returned_on", "opt_text"),
            ("condition", "member", specs.PPE_CONDITIONS, "good"),
        ),
    ),
)

SLING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "lifting_slings",
        "lifting_sling",
        (
            ("kind", "member", specs.SLING_KINDS, None),
            ("rated_kg", "int"),
            ("legs", "int"),
            ("exam_interval_days", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.SLING_STATUSES, "in_service"),
        ),
    ),
    coded_section(
        "sling_exams",
        "sling_exam",
        (
            ("sling_id", "ref", "lifting_sling", "sling_code"),
            ("result", "member", specs.SLING_RESULTS, None),
            _EXAMINED,
        ),
    ),
)

FLASK_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "moulding_flasks",
        "moulding_flask",
        (
            ("material", "member", specs.FLASK_MATERIALS, None),
            ("length_mm", "int"),
            ("width_mm", "int"),
            ("depth_mm", "int"),
            ("rated_uses", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.FLASK_STATUSES, "spare"),
        ),
    ),
    coded_section(
        "flask_uses",
        "flask_uses",
        (
            ("flask_id", "ref", "moulding_flask", "flask_code"),
            ("mould_code", "text"),
            ("uses", "int"),
            ("used_on", "text"),
        ),
    ),
    coded_section(
        "flask_events",
        "flask_event",
        (
            ("flask_id", "ref", "moulding_flask", "flask_code"),
            ("event", "member", specs.FLASK_EVENTS, None),
            ("cost_cents", "int0"),
            ("event_on", "text"),
        ),
    ),
)

FILTER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "ceramic_filters",
        "ceramic_filter",
        (
            ("material", "member", specs.FILTER_MATERIALS, None),
            ("pore_ppi", "int"),
            ("size_mm", "int"),
            ("batch", "text0"),
            ("cost_cents", "int0"),
            ("status", "member", specs.FILTER_STATUSES, "in_stock"),
        ),
    ),
    coded_section(
        "filter_uses",
        "filter_use",
        (
            ("filter_id", "ref", "ceramic_filter", "filter_code"),
            ("heat_code", "text"),
            ("metal_kg", "int"),
            ("verdict", "member", specs.FILTER_VERDICTS, None),
            ("used_on", "text"),
        ),
    ),
)

THERMOGRAPHY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "thermography_surveys",
        "thermography_survey",
        (
            ("asset_code", "text"),
            ("asset_kind", "member", specs.THERMOGRAPHY_ASSETS, None),
            ("ambient_tenth_c", "int"),
            _SURVEYED,
        ),
    ),
    coded_section(
        "thermography_hotspots",
        "thermography_hotspot",
        (
            ("survey_id", "ref", "thermography_survey", "survey_code"),
            ("point", "text"),
            ("temperature_tenth_c", "int"),
            ("reference_tenth_c", "int"),
            ("load_bp", "int"),
            ("severity", "member", specs.HOTSPOT_SEVERITIES, None),
            ("resolved_on", "opt_text"),
        ),
    ),
)

BLADE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "saw_blades",
        "saw_blade",
        (
            ("kind", "member", specs.BLADE_KINDS, None),
            ("diameter_mm", "int"),
            ("teeth", "int0"),
            ("rated_cuts", "int"),
            ("cost_cents", "int0"),
            ("status", "member", specs.BLADE_STATUSES, "spare"),
        ),
    ),
    coded_section(
        "blade_cuts",
        "blade_cuts",
        (
            ("blade_id", "ref", "saw_blade", "blade_code"),
            ("part_code", "text"),
            ("cuts", "int"),
            ("material", "text0"),
            ("cut_on", "text"),
        ),
    ),
    coded_section(
        "blade_events",
        "blade_event",
        (
            ("blade_id", "ref", "saw_blade", "blade_code"),
            ("event", "member", specs.BLADE_EVENTS, None),
            ("cost_cents", "int0"),
            ("event_on", "text"),
        ),
    ),
)

VESSEL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "pressure_vessels",
        "pressure_vessel",
        (
            ("location", "text"),
            ("kind", "member", specs.VESSEL_KINDS, None),
            ("design_pressure_kpa", "int"),
            ("nominal_thickness_milli_mm", "int"),
            ("minimum_thickness_milli_mm", "int"),
            ("commissioned_on", "text"),
            ("status", "member", specs.VESSEL_STATUSES, "in_service"),
        ),
    ),
    coded_section(
        "vessel_readings",
        "vessel_reading",
        (
            ("vessel_id", "ref", "pressure_vessel", "vessel_code"),
            ("point", "text0"),
            ("thickness_milli_mm", "int"),
            _MEASURED,
        ),
    ),
    coded_section(
        "vessel_examinations",
        "vessel_examination",
        (
            ("vessel_id", "ref", "pressure_vessel", "vessel_code"),
            ("examination_kind", "member", specs.EXAMINATION_KINDS, None),
            ("result", "member", specs.EXAMINATION_RESULTS, None),
            ("cost_cents", "int0"),
            _EXAMINED,
        ),
    ),
)
