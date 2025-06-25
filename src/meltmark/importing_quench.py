"""Bundle import for quench sections: tanks with bath limits,
tests with derived verdicts, and quench loads, restored by
business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

QUENCH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "quench_tanks",
        "quench_tank",
        (
            _CODE,
            ("name", "text"),
            ("medium", "member", specs.QUENCH_MEDIA, None),
            ("volume_litres", "int"),
            ("status", "member", specs.QUENCH_TANK_STATUSES, "in_service"),
            ("temp_min_c", "int"),
            ("temp_max_c", "int"),
            ("concentration_min_bp", "int0"),
            ("concentration_max_bp", "int"),
            ("agitation_min_litres_min", "int0"),
            ("test_interval_days", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "quench_tests",
        "quench_test",
        (
            _CODE,
            ("tank_id", "ref", "quench_tank", "tank_code"),
            ("tested_on", "text"),
            ("temp_c", "int"),
            ("concentration_bp", "int0"),
            ("agitation_litres_min", "int0"),
            ("verdict", "member", specs.QUENCH_VERDICTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "quench_loads",
        "quench_load",
        (
            _CODE,
            ("tank_id", "ref", "quench_tank", "tank_code"),
            ("part_number", "text"),
            ("mass_kg", "int"),
            ("entry_temp_c", "int"),
            ("loaded_on", "text"),
            ("bath_temp_after_c", "opt_int"),
            _NOTES,
            _ACTOR,
        ),
    ),
)
