"""Bundle import for coating-line sections: lines, runs with
derived film/cure verdicts, and material use, restored by
business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

COATING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "coating_lines",
        "coating_line",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.COATING_KINDS, None),
            ("status", "member", specs.COATING_LINE_STATUSES, "standby"),
            ("film_min_micron", "int"),
            ("film_max_micron", "int"),
            ("cure_min_c", "int0"),
            ("cure_max_c", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "coating_runs",
        "coating_run",
        (
            _CODE,
            ("line_id", "ref", "coating_line", "line_code"),
            ("part_number", "text"),
            ("quantity", "int"),
            ("run_on", "text"),
            ("film_micron", "int"),
            ("cure_temp_c", "int0"),
            ("verdict", "member", specs.COATING_VERDICTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "coating_materials",
        "coating_material",
        (
            _CODE,
            ("line_id", "ref", "coating_line", "line_code"),
            ("used_on", "text"),
            ("kg", "int"),
            ("cost_cents", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)
