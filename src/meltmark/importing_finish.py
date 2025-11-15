"""Bundle import for finishing and dispatch sections, restored
by business code. Consolidated from the single-domain import
modules so the shared header and field shorthands live once."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

# Dispatch yard: bays, loadings with derived weight/restraint
# verdicts, and bay checks.
DISPATCH_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "dispatch_bays",
        "dispatch_bay",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.BAY_STATUSES, "open"),
            ("weight_limit_kg", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "loadings",
        "loading",
        (
            _CODE,
            ("bay_id", "ref", "dispatch_bay", "bay_code"),
            ("vehicle_ref", "text"),
            ("loaded_on", "text"),
            ("weight_kg", "int"),
            ("quantity", "int0"),
            ("restraint", "member", specs.RESTRAINT_RESULTS, None),
            ("verdict", "member", specs.LOADING_VERDICTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "bay_checks",
        "bay_check",
        (
            _CODE,
            ("bay_id", "ref", "dispatch_bay", "bay_code"),
            ("checked_on", "text"),
            ("result", "member", specs.RESTRAINT_RESULTS, None),
            _NOTES,
            _ACTOR,
        ),
    ),
)

# Sand reclamation: reclaimers, batches with derived
# recovery/LOI verdicts, and energy use.
RECLAIM_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "reclaimers",
        "reclaimer",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.RECLAIMER_KINDS, None),
            ("status", "member", specs.RECLAIMER_STATUSES, "standby"),
            ("capacity_kg_per_hour", "int"),
            ("recovery_min_bp", "int"),
            ("loi_max_bp", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "reclaim_batches",
        "reclaim_batch",
        (
            _CODE,
            ("reclaimer_id", "ref", "reclaimer", "reclaimer_code"),
            ("run_on", "text"),
            ("input_kg", "int"),
            ("output_kg", "int"),
            ("loi_bp", "int0"),
            ("verdict", "member", specs.RECLAIM_VERDICTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "reclaim_energy",
        "reclaim_energy",
        (
            _CODE,
            ("reclaimer_id", "ref", "reclaimer", "reclaimer_code"),
            ("used_on", "text"),
            ("kwh_milli", "int"),
            ("cost_cents", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

# Shakeout lines: lines, runs with derived temperature/cooling
# verdicts, and sand returns.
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

# Core storage: stores, batches with shelf-life status, and
# humidity readings.
CORE_STORE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "core_stores",
        "core_store",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.CORE_STORE_STATUSES, "open"),
            ("humidity_max_bp", "int"),
            ("shelf_life_days", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "core_batches",
        "core_batch",
        (
            _CODE,
            ("store_id", "ref", "core_store", "store_code"),
            ("part_number", "text"),
            ("quantity", "int"),
            ("stored_on", "text"),
            ("status", "member", specs.CORE_BATCH_STATUSES, "stored"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "core_store_readings",
        "core_store_reading",
        (
            _CODE,
            ("store_id", "ref", "core_store", "store_code"),
            ("read_on", "text"),
            ("humidity_bp", "int"),
            ("temperature_c", "int0"),
            ("verdict", "member", specs.CORE_STORAGE_VERDICTS, None),
            _ACTOR,
        ),
    ),
)

# Burners: combustion windows, flue readings with derived
# verdicts, and safeguard safety tests.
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

# Quench: tanks with bath limits, tests with derived verdicts,
# and quench loads.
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

# Cooling water: systems with recorded chemistry limits, tests
# with derived verdicts, and treatments.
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

# Induction coils: coils, insulation tests with derived
# verdicts, and repairs.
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

# Compressed air: compressors, the leak register with derived
# flow and severity, and header readings.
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
