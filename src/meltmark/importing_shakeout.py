"""Bundle import for shakeout-line sections: lines, runs with
derived temperature/cooling verdicts, and sand returns,
restored by business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

SHAKEOUT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "shakeout_lines",
        "shakeout_line",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.SHAKEOUT_LINE_STATUSES, "standby"),
            ("temp_max_c", "int"),
            ("cooling_min_minutes", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "shakeout_runs",
        "shakeout_run",
        (
            _CODE,
            ("line_id", "ref", "shakeout_line", "line_code"),
            ("part_number", "text"),
            ("quantity", "int"),
            ("run_on", "text"),
            ("temp_c", "int"),
            ("cooling_minutes", "int0"),
            ("verdict", "member", specs.SHAKEOUT_VERDICTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "sand_returns",
        "sand_return",
        (
            _CODE,
            ("line_id", "ref", "shakeout_line", "line_code"),
            ("returned_on", "text"),
            ("kg", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
)
