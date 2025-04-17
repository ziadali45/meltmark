"""Bundle import for burner sections: burners with combustion
windows, flue readings with derived verdicts, and safeguard
safety tests, restored by business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

BURNER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "burners",
        "burner",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.BURNER_KINDS, None),
            ("furnace_code", "text0"),
            ("rated_kw_milli", "int"),
            ("status", "member", specs.BURNER_STATUSES, "standby"),
            ("oxygen_min_bp", "int"),
            ("oxygen_max_bp", "int"),
            ("co_max_ppm", "int"),
            ("safety_test_interval_days", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "flue_readings",
        "flue_reading",
        (
            _CODE,
            ("burner_id", "ref", "burner", "burner_code"),
            ("read_on", "text"),
            ("oxygen_bp", "int"),
            ("co_ppm", "int0"),
            ("flue_temp_c", "int0"),
            ("excess_air_bp", "int"),
            ("verdict", "member", specs.FLUE_VERDICTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "burner_safety_tests",
        "burner_safety_test",
        (
            _CODE,
            ("burner_id", "ref", "burner", "burner_code"),
            ("kind", "member", specs.SAFETY_TEST_KINDS, None),
            ("tested_on", "text"),
            ("result", "member", specs.SAFETY_TEST_RESULTS, None),
            ("next_due_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)
