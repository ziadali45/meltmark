"""Bundle import for shot-blast sections: machines, runs with
derived profile verdicts, and media top-ups, restored by
business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

BLAST_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "blast_machines",
        "blast_machine",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.BLAST_MACHINE_KINDS, None),
            ("status", "member", specs.BLAST_MACHINE_STATUSES, "standby"),
            ("media_kind", "member", specs.MEDIA_KINDS, None),
            ("media_size_milli_mm", "int"),
            ("wheel_kw_milli", "int0"),
            ("profile_min_milli_mm", "int0"),
            ("profile_max_milli_mm", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "blast_runs",
        "blast_run",
        (
            _CODE,
            ("machine_id", "ref", "blast_machine", "machine_code"),
            ("part_number", "text"),
            ("quantity", "int"),
            ("run_on", "text"),
            ("minutes", "int"),
            ("grade", "member", specs.CLEANLINESS_GRADES, None),
            ("profile_milli_mm", "int0"),
            ("verdict", "text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "media_topups",
        "media_topup",
        (
            _CODE,
            ("machine_id", "ref", "blast_machine", "machine_code"),
            ("topped_on", "text"),
            ("kg", "int"),
            ("cost_cents", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)
