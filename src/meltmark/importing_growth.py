"""Bundle import for the growth sections. Recorded state is restored
by business code without re-applying effects: a completed
examination keeps the result its indications derived."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

NDT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "ndt_examinations",
        "ndt_examination",
        (
            _CODE,
            ("lot_id", "opt_ref", "lot", "lot_code"),
            ("part_number", "text"),
            ("method", "member", specs.NDT_METHODS, None),
            ("standard", "text0"),
            ("inspector", "text0"),
            ("examined_on", "text"),
            ("quantity", "int"),
            ("status", "member", specs.NDT_STATUSES, "open"),
            ("result", "opt_member", specs.NDT_RESULTS),
            ("completed_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "ndt_indications",
        "ndt_indication",
        (
            _CODE,
            ("examination_id", "ref", "ndt_examination", "examination_code"),
            ("kind", "member", specs.INDICATION_KINDS, None),
            ("size_milli_mm", "int0"),
            ("location", "text0"),
            ("disposition", "member", specs.INDICATION_DISPOSITIONS, None),
            _ACTOR,
        ),
    ),
)
