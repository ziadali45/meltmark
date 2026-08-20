"""Bundle import for finishing and dispatch sections, restored
by business code. Consolidated from the single-domain import
modules so the shared header and field shorthands live once."""

from meltmark import specs
from meltmark.bundle_rows import DESCRIPTION_FIELD as _DESCRIPTION
from meltmark.bundle_rows import NEXT_DUE_TEXT_FIELD as _NEXT_DUE_TEXT
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, coded_section, event_section

# Dispatch yard: bays, loadings with derived weight/restraint
# verdicts, and bay checks.
DISPATCH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "dispatch_bays",
        "dispatch_bay",
        (
            ("name", "text"),
            ("status", "member", specs.BAY_STATUSES, "open"),
            ("weight_limit_kg", "int"),
        ),
    ),
    event_section(
        "loadings",
        "loading",
        (
            ("bay_id", "ref", "dispatch_bay", "bay_code"),
            ("vehicle_ref", "text"),
            ("loaded_on", "text"),
            ("weight_kg", "int"),
            ("quantity", "int0"),
            ("restraint", "member", specs.RESTRAINT_RESULTS, None),
            ("verdict", "member", specs.LOADING_VERDICTS, None),
        ),
    ),
    coded_section(
        "bay_checks",
        "bay_check",
        (
            ("bay_id", "ref", "dispatch_bay", "bay_code"),
            ("checked_on", "text"),
            ("result", "member", specs.RESTRAINT_RESULTS, None),
        ),
    ),
)

# Sand reclamation: reclaimers, batches with derived
# recovery/LOI verdicts, and energy use.
RECLAIM_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "reclaimers",
        "reclaimer",
        (
            ("name", "text"),
            ("kind", "member", specs.RECLAIMER_KINDS, None),
            ("status", "member", specs.RECLAIMER_STATUSES, "standby"),
            ("capacity_kg_per_hour", "int"),
            ("recovery_min_bp", "int"),
            ("loi_max_bp", "int"),
        ),
    ),
    event_section(
        "reclaim_batches",
        "reclaim_batch",
        (
            ("reclaimer_id", "ref", "reclaimer", "reclaimer_code"),
            ("run_on", "text"),
            ("input_kg", "int"),
            ("output_kg", "int"),
            ("loi_bp", "int0"),
            ("verdict", "member", specs.RECLAIM_VERDICTS, None),
        ),
    ),
    coded_section(
        "reclaim_energy",
        "reclaim_energy",
        (
            ("reclaimer_id", "ref", "reclaimer", "reclaimer_code"),
            ("used_on", "text"),
            ("kwh_milli", "int"),
            ("cost_cents", "int0"),
        ),
    ),
)

# Shakeout lines: lines, runs with derived temperature/cooling
# verdicts, and sand returns.
SHAKEOUT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "shakeout_lines",
        "shakeout_line",
        (
            ("name", "text"),
            ("status", "member", specs.SHAKEOUT_LINE_STATUSES, "standby"),
            ("temp_max_c", "int"),
            ("cooling_min_minutes", "int0"),
        ),
    ),
    event_section(
        "shakeout_runs",
        "shakeout_run",
        (
            ("line_id", "ref", "shakeout_line", "line_code"),
            _PART,
            ("quantity", "int"),
            ("run_on", "text"),
            ("temp_c", "int"),
            ("cooling_minutes", "int0"),
            ("verdict", "member", specs.SHAKEOUT_VERDICTS, None),
        ),
    ),
    coded_section(
        "sand_returns",
        "sand_return",
        (
            ("line_id", "ref", "shakeout_line", "line_code"),
            ("returned_on", "text"),
            ("kg", "int"),
        ),
    ),
)

# Core storage: stores, batches with shelf-life status, and
# humidity readings.
CORE_STORE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "core_stores",
        "core_store",
        (
            ("name", "text"),
            ("status", "member", specs.CORE_STORE_STATUSES, "open"),
            ("humidity_max_bp", "int"),
            ("shelf_life_days", "int"),
        ),
    ),
    event_section(
        "core_batches",
        "core_batch",
        (
            ("store_id", "ref", "core_store", "store_code"),
            _PART,
            ("quantity", "int"),
            ("stored_on", "text"),
            ("status", "member", specs.CORE_BATCH_STATUSES, "stored"),
        ),
    ),
    event_section(
        "core_store_readings",
        "core_store_reading",
        (
            ("store_id", "ref", "core_store", "store_code"),
            ("read_on", "text"),
            ("humidity_bp", "int"),
            ("temperature_c", "int0"),
            ("verdict", "member", specs.CORE_STORAGE_VERDICTS, None),
        ),
    ),
)

# Burners: combustion windows, flue readings with derived
# verdicts, and safeguard safety tests.
BURNER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "burners",
        "burner",
        (
            ("name", "text"),
            ("kind", "member", specs.BURNER_KINDS, None),
            ("furnace_code", "text0"),
            ("rated_kw_milli", "int"),
            ("status", "member", specs.BURNER_STATUSES, "standby"),
            ("oxygen_min_bp", "int"),
            ("oxygen_max_bp", "int"),
            ("co_max_ppm", "int"),
            ("safety_test_interval_days", "int"),
        ),
    ),
    event_section(
        "flue_readings",
        "flue_reading",
        (
            ("burner_id", "ref", "burner", "burner_code"),
            ("read_on", "text"),
            ("oxygen_bp", "int"),
            ("co_ppm", "int0"),
            ("flue_temp_c", "int0"),
            ("excess_air_bp", "int"),
            ("verdict", "member", specs.FLUE_VERDICTS, None),
        ),
    ),
    coded_section(
        "burner_safety_tests",
        "burner_safety_test",
        (
            ("burner_id", "ref", "burner", "burner_code"),
            ("kind", "member", specs.SAFETY_TEST_KINDS, None),
            ("tested_on", "text"),
            ("result", "member", specs.SAFETY_TEST_RESULTS, None),
            _NEXT_DUE_TEXT,
        ),
    ),
)

# Quench: tanks with bath limits, tests with derived verdicts,
# and quench loads.
QUENCH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "quench_tanks",
        "quench_tank",
        (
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
        ),
    ),
    event_section(
        "quench_tests",
        "quench_test",
        (
            ("tank_id", "ref", "quench_tank", "tank_code"),
            ("tested_on", "text"),
            ("temp_c", "int"),
            ("concentration_bp", "int0"),
            ("agitation_litres_min", "int0"),
            ("verdict", "member", specs.QUENCH_VERDICTS, None),
        ),
    ),
    coded_section(
        "quench_loads",
        "quench_load",
        (
            ("tank_id", "ref", "quench_tank", "tank_code"),
            _PART,
            ("mass_kg", "int"),
            ("entry_temp_c", "int"),
            ("loaded_on", "text"),
            ("bath_temp_after_c", "opt_int"),
        ),
    ),
)

# Cooling water: systems with recorded chemistry limits, tests
# with derived verdicts, and treatments.
COOLING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "cooling_systems",
        "cooling_system",
        (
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
        ),
    ),
    event_section(
        "water_tests",
        "water_test",
        (
            ("system_id", "ref", "cooling_system", "system_code"),
            ("tested_on", "text"),
            ("ph_milli", "int"),
            ("conductivity_us", "int"),
            ("makeup_conductivity_us", "int"),
            ("hardness_mg_l", "int"),
            ("chlorine_milli_mg_l", "int0"),
            ("verdict", "member", specs.WATER_TEST_VERDICTS, None),
            ("cycles_milli", "int"),
        ),
    ),
    coded_section(
        "water_treatments",
        "water_treatment",
        (
            ("system_id", "ref", "cooling_system", "system_code"),
            ("kind", "member", specs.WATER_TREATMENT_KINDS, None),
            ("treated_on", "text"),
            ("quantity_milli", "int0"),
            ("unit", "text0"),
            ("cost_cents", "int0"),
        ),
    ),
)

# Induction coils: coils, insulation tests with derived
# verdicts, and repairs.
COIL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "induction_coils",
        "induction_coil",
        (
            ("furnace_code", "text"),
            ("turns", "int"),
            ("rated_kw_milli", "int"),
            ("status", "member", specs.COIL_STATUSES, "in_service"),
            ("insulation_min_megaohm_milli", "int"),
            ("outlet_temp_max_c", "int"),
            ("test_interval_days", "int"),
        ),
    ),
    event_section(
        "coil_tests",
        "coil_test",
        (
            ("coil_id", "ref", "induction_coil", "coil_code"),
            ("tested_on", "text"),
            ("insulation_megaohm_milli", "int"),
            ("outlet_temp_c", "int0"),
            ("inlet_temp_c", "int0"),
            ("verdict", "member", specs.COIL_VERDICTS, None),
        ),
    ),
    event_section(
        "coil_repairs",
        "coil_repair",
        (
            ("coil_id", "ref", "induction_coil", "coil_code"),
            ("repaired_on", "text"),
            _DESCRIPTION,
            ("cost_cents", "int0"),
            ("downtime_minutes", "int0"),
        ),
    ),
)

# Compressed air: compressors, the leak register with derived
# flow and severity, and header readings.
AIR_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "compressors",
        "compressor",
        (
            ("name", "text"),
            ("kind", "member", specs.COMPRESSOR_KINDS, None),
            ("rated_kw_milli", "int"),
            ("rated_flow_litres_min", "int"),
            ("header_pressure_deci_kpa", "int"),
            ("specific_power_milli_kw_per_m3_min", "int"),
            ("energy_cents_per_kwh", "int0"),
            ("running_hours_milli", "int0"),
            ("status", "member", specs.COMPRESSOR_STATUSES, "standby"),
        ),
    ),
    coded_section(
        "air_leaks",
        "air_leak",
        (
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
        ),
    ),
    event_section(
        "air_readings",
        "air_reading",
        (
            ("compressor_id", "ref", "compressor", "compressor_code"),
            ("read_on", "text"),
            ("pressure_deci_kpa", "int"),
            ("dew_point_milli_c", "int"),
            ("flow_litres_min", "int0"),
            ("energy_kwh_milli", "int0"),
        ),
    ),
)
