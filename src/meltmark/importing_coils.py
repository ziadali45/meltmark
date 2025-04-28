"""Bundle import for induction-coil sections: coils, insulation
tests with derived verdicts, and repairs, restored by business
code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

COIL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "induction_coils",
        "induction_coil",
        (
            _CODE,
            ("furnace_code", "text"),
            ("turns", "int"),
            ("rated_kw_milli", "int"),
            ("status", "member", specs.COIL_STATUSES, "in_service"),
            ("insulation_min_megaohm_milli", "int"),
            ("outlet_temp_max_c", "int"),
            ("test_interval_days", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "coil_tests",
        "coil_test",
        (
            _CODE,
            ("coil_id", "ref", "induction_coil", "coil_code"),
            ("tested_on", "text"),
            ("insulation_megaohm_milli", "int"),
            ("outlet_temp_c", "int0"),
            ("inlet_temp_c", "int0"),
            ("verdict", "member", specs.COIL_VERDICTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "coil_repairs",
        "coil_repair",
        (
            _CODE,
            ("coil_id", "ref", "induction_coil", "coil_code"),
            ("repaired_on", "text"),
            ("description", "text"),
            ("cost_cents", "int0"),
            ("downtime_minutes", "int0"),
            _ACTOR,
        ),
    ),
)
