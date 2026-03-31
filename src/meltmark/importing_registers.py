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
