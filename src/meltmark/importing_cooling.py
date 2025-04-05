"""Bundle import for cooling water sections: systems with their
recorded chemistry limits, tests with derived verdicts, and
treatments, restored by business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

COOLING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "cooling_systems",
        "cooling_system",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.COOLING_SYSTEM_KINDS, None),
            ("serves", "text0"),
            ("volume_litres", "int"),
            ("flow_litres_min", "int0"),
            ("status", "member", specs.COOLING_SYSTEM_STATUSES, "active"),
            ("ph_min_milli", "int"),
            ("ph_max_milli", "int"),
            ("conductivity_max_us", "int"),
            ("hardness_max_mg_l", "int"),
            ("cycles_max_milli", "int"),
            ("test_interval_days", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "water_tests",
        "water_test",
        (
            _CODE,
            ("system_id", "ref", "cooling_system", "system_code"),
            ("tested_on", "text"),
            ("ph_milli", "int"),
            ("conductivity_us", "int"),
            ("makeup_conductivity_us", "int"),
            ("hardness_mg_l", "int"),
            ("chlorine_milli_mg_l", "int0"),
            ("verdict", "member", specs.WATER_TEST_VERDICTS, None),
            ("cycles_milli", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "water_treatments",
        "water_treatment",
        (
            _CODE,
            ("system_id", "ref", "cooling_system", "system_code"),
            ("kind", "member", specs.WATER_TREATMENT_KINDS, None),
            ("treated_on", "text"),
            ("quantity_milli", "int0"),
            ("unit", "text0"),
            ("cost_cents", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)
