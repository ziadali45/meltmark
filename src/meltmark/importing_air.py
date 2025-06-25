"""Bundle import for compressed air sections: compressors, the
leak register with derived flow and severity, and header
readings, restored by business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

AIR_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "compressors",
        "compressor",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.COMPRESSOR_KINDS, None),
            ("rated_kw_milli", "int"),
            ("rated_flow_litres_min", "int"),
            ("header_pressure_deci_kpa", "int"),
            ("specific_power_milli_kw_per_m3_min", "int"),
            ("energy_cents_per_kwh", "int0"),
            ("running_hours_milli", "int0"),
            ("status", "member", specs.COMPRESSOR_STATUSES, "standby"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "air_leaks",
        "air_leak",
        (
            _CODE,
            ("compressor_id", "opt_ref", "compressor", "compressor_code"),
            ("location", "text"),
            ("orifice_milli_mm", "int"),
            ("pressure_deci_kpa", "int"),
            ("flow_litres_min_milli", "int"),
            ("severity", "member", specs.LEAK_SEVERITIES, None),
            ("status", "member", specs.LEAK_STATUSES, "open"),
            ("found_on", "text"),
            ("repaired_on", "opt_text"),
            ("repair_cost_cents", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "air_readings",
        "air_reading",
        (
            _CODE,
            ("compressor_id", "ref", "compressor", "compressor_code"),
            ("read_on", "text"),
            ("pressure_deci_kpa", "int"),
            ("dew_point_milli_c", "int"),
            ("flow_litres_min", "int0"),
            ("energy_kwh_milli", "int0"),
            _ACTOR,
        ),
    ),
)
