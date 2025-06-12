"""Bundle import for pattern-rack sections: racks, condition
inspections, repairs and loans, restored by business code."""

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
