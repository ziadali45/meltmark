"""Bundle import for fettling-cell sections: cells, wheel
checks with derived results, and shift output, restored by
business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

FETTLING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "fettling_cells",
        "fettling_cell",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.FETTLING_CELL_STATUSES, "standby"),
            ("wheel_kind", "member", specs.WHEEL_KINDS, None),
            ("wheel_diameter_min_mm", "int"),
            ("extraction_min_milli_ms", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "wheel_checks",
        "wheel_check",
        (
            _CODE,
            ("cell_id", "ref", "fettling_cell", "cell_code"),
            ("checked_on", "text"),
            ("wheel_diameter_mm", "int"),
            ("extraction_milli_ms", "int0"),
            ("result", "member", specs.WHEEL_CHECK_RESULTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "fettling_shifts",
        "fettling_shift",
        (
            _CODE,
            ("cell_id", "ref", "fettling_cell", "cell_code"),
            ("part_number", "text"),
            ("quantity", "int"),
            ("minutes", "int"),
            ("worked_on", "text"),
            _ACTOR,
        ),
    ),
)
