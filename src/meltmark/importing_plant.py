"""Bundle import for the plant-floor sections added after the
growth sections, restored by business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, recorded_section

SIMULATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "simulation_runs",
        "simulation_run",
        (
            _CODE,
            _PART,
            ("alloy_code", "text"),
            ("software", "text0"),
            ("mesh_elements", "int0"),
            ("pouring_temp_c", "int"),
            ("mould_temp_c", "int"),
            ("predicted_shrinkage_bp", "int"),
            ("predicted_porosity_bp", "int"),
            ("status", "member", specs.SIMULATION_STATUSES, "draft"),
            ("run_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "simulation_findings",
        "simulation_finding",
        (
            _CODE,
            ("run_id", "ref", "simulation_run", "run_code"),
            ("kind", "member", specs.SIMULATION_FINDING_KINDS, None),
            ("location", "text0"),
            ("severity_bp", "int"),
            ("disposition", "member", specs.SIMULATION_DISPOSITIONS, "open"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "simulation_actuals",
        "simulation_actual",
        (
            _CODE,
            ("run_id", "ref", "simulation_run", "run_code"),
            ("lot_code", "text0"),
            ("quantity", "int"),
            ("scrap_quantity", "int0"),
            ("actual_porosity_bp", "int"),
            ("porosity_error_bp", "int"),
            ("verdict", "member", specs.SIMULATION_VERDICTS, None),
            ("compared_on", "text"),
            _ACTOR,
        ),
    ),
)

LEV_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lev_hoods",
        "lev_hood",
        (
            _CODE,
            ("name", "text"),
            ("area", "text0"),
            ("kind", "member", specs.LEV_HOOD_KINDS, None),
            ("design_velocity_milli_ms", "int"),
            ("duct_diameter_mm", "int0"),
            ("status", "member", specs.LEV_HOOD_STATUSES, "standby"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "lev_readings",
        "lev_reading",
        (
            _CODE,
            ("hood_id", "ref", "lev_hood", "hood_code"),
            ("read_on", "text"),
            ("face_velocity_milli_ms", "int"),
            ("duct_pressure_pa", "int0"),
            ("verdict", "member", specs.LEV_VERDICTS, None),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "lev_filter_changes",
        "lev_filter_change",
        (
            _CODE,
            ("hood_id", "ref", "lev_hood", "hood_code"),
            ("kind", "member", specs.LEV_FILTER_KINDS, None),
            ("changed_on", "text"),
            ("pressure_drop_pa", "int0"),
            ("cost_cents", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

LUBRICATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lube_points",
        "lube_point",
        (
            _CODE,
            ("name", "text"),
            ("asset_code", "text0"),
            ("lubricant", "text"),
            ("kind", "member", specs.LUBE_KINDS, None),
            ("interval_days", "int"),
            ("dose_ml", "int0"),
            ("status", "member", specs.LUBE_POINT_STATUSES, "active"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "lube_completions",
        "lube_completion",
        (
            _CODE,
            ("point_id", "ref", "lube_point", "point_code"),
            ("done_on", "text"),
            ("quantity_ml", "int0"),
            ("condition", "member", specs.LUBE_CONDITIONS, "ok"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

BULK_GAS_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "gas_tanks",
        "gas_tank",
        (
            _CODE,
            ("name", "text"),
            ("gas", "member", specs.BULK_GASES, None),
            ("capacity_litres", "int"),
            ("reorder_litres", "int0"),
            ("status", "member", specs.GAS_TANK_STATUSES, "in_service"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "gas_events",
        "gas_event",
        (
            _CODE,
            ("tank_id", "ref", "gas_tank", "tank_code"),
            ("kind", "member", specs.GAS_EVENT_KINDS, None),
            ("litres", "int"),
            ("event_on", "text"),
            ("cost_cents", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

# Shot-blast sections, consolidated here from their own module:
# machines, runs with derived profile verdicts, media top-ups.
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

DEGASSING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "degassers",
        "degasser",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.DEGASSER_KINDS, None),
            ("rotor_rpm", "int0"),
            ("hydrogen_limit_milli", "int"),
            ("status", "member", specs.DEGASSER_STATUSES, "available"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "degas_treatments",
        "degas_treatment",
        (
            _CODE,
            ("degasser_id", "ref", "degasser", "degasser_code"),
            ("heat_code", "text0"),
            ("alloy_code", "text0"),
            ("minutes", "int"),
            ("hydrogen_before_milli", "int"),
            ("hydrogen_after_milli", "int"),
            ("verdict", "member", specs.DEGAS_VERDICTS, None),
            ("treated_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

SHELL_ROOM_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "shell_builds",
        "shell_build",
        (
            _CODE,
            _PART,
            ("pattern_code", "text0"),
            ("target_layers", "int"),
            ("status", "member", specs.SHELL_BUILD_STATUSES, "building"),
            ("started_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "shell_layers",
        "shell_layer",
        (
            _CODE,
            ("build_id", "ref", "shell_build", "build_code"),
            ("layer_no", "int"),
            ("kind", "member", specs.SHELL_LAYER_KINDS, None),
            ("slurry", "text0"),
            ("stucco", "text0"),
            ("dried_minutes", "int0"),
            ("applied_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

SURCHARGE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "surcharge_indexes",
        "surcharge_index",
        (
            _CODE,
            ("name", "text"),
            ("metal", "member", specs.SURCHARGE_METALS, None),
            ("base_cents_per_kg", "int"),
            ("status", "member", specs.SURCHARGE_INDEX_STATUSES, "active"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "surcharge_points",
        "surcharge_point",
        (
            _CODE,
            ("index_id", "ref", "surcharge_index", "index_code"),
            ("period", "text"),
            ("value_cents_per_kg", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

# Coating-line sections, consolidated here from their own module:
# lines, runs with derived film/cure verdicts, and material use.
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

# Fettling-cell sections, consolidated here from their own
# module: cells, wheel checks, and shift output.
FETTLING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "fettling_cells",
        "fettling_cell",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.FETTLING_CELL_STATUSES, "standby"),
            ("wheel_kind", "member", specs.WHEEL_KINDS, None),
            ("wheel_diameter_min_mm", "int"),
            ("extraction_min_milli_ms", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "wheel_checks",
        "wheel_check",
        (
            _CODE,
            ("cell_id", "ref", "fettling_cell", "cell_code"),
            ("checked_on", "text"),
            ("wheel_diameter_mm", "int"),
            ("extraction_milli_ms", "int0"),
            ("result", "member", specs.WHEEL_CHECK_RESULTS, None),
            _ACTOR,
        ),
    ),
    recorded_section(
        "fettling_shifts",
        "fettling_shift",
        (
            _CODE,
            ("cell_id", "ref", "fettling_cell", "cell_code"),
            ("part_number", "text"),
            ("quantity", "int"),
            ("minutes", "int"),
            ("worked_on", "text"),
            _ACTOR,
        ),
    ),
)

# Pattern racks: racks, condition inspections, repairs and
# loans, consolidated here from their own module.
PATTERN_RACK_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "pattern_racks",
        "pattern_rack",
        (
            _CODE,
            ("name", "text"),
            ("status", "member", specs.RACK_STATUSES, "open"),
            ("capacity", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "pattern_inspections",
        "pattern_inspection",
        (
            _CODE,
            ("rack_id", "ref", "pattern_rack", "rack_code"),
            ("pattern_code", "text"),
            ("inspected_on", "text"),
            ("condition", "member", specs.PATTERN_CONDITIONS, None),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "pattern_repairs",
        "pattern_repair",
        (
            _CODE,
            ("rack_id", "ref", "pattern_rack", "rack_code"),
            ("pattern_code", "text"),
            ("opened_on", "text"),
            ("status", "member", specs.PATTERN_REPAIR_STATUSES, "open"),
            ("cost_cents", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "pattern_loans",
        "pattern_loan",
        (
            _CODE,
            ("rack_id", "ref", "pattern_rack", "rack_code"),
            ("pattern_code", "text"),
            ("borrower", "text"),
            ("loaned_on", "text"),
            ("due_on", "text"),
            ("returned_on", "text"),
            ("status", "member", specs.PATTERN_LOAN_STATUSES, "out"),
            _ACTOR,
        ),
    ),
)

CORE_SHOOTER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "core_shooters",
        "core_shooter",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.SHOOTER_KINDS, "cold_box"),
            ("amine_limit_milli_ppm", "int0"),
            ("status", "member", specs.SHOOTER_STATUSES, "available"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "shooter_shots",
        "shooter_shot",
        (
            _CODE,
            ("shooter_id", "ref", "core_shooter", "shooter_code"),
            ("core_box", "text"),
            ("part_number", "text0"),
            ("sand_kg", "int"),
            ("amine_ml", "int0"),
            ("cure_seconds", "int0"),
            ("good_cores", "int"),
            ("scrap_cores", "int0"),
            ("shot_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "scrubber_readings",
        "scrubber_reading",
        (
            _CODE,
            ("shooter_id", "ref", "core_shooter", "shooter_code"),
            ("read_on", "text"),
            ("amine_milli_ppm", "int"),
            ("verdict", "member", specs.SCRUBBER_VERDICTS, None),
            _NOTES,
            _ACTOR,
        ),
    ),
)

SURVEILLANCE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "surveillance_programmes",
        "surveillance_programme",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.SURVEILLANCE_KINDS, None),
            ("interval_days", "int"),
            ("status", "member", specs.SURVEILLANCE_STATUSES, "active"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "surveillance_enrolments",
        "surveillance_enrolment",
        (
            _CODE,
            ("programme_id", "ref", "surveillance_programme", "programme_code"),
            ("employee_code", "text"),
            ("enrolled_on", "text"),
            ("status", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "surveillance_tests",
        "surveillance_test",
        (
            _CODE,
            ("enrolment_id", "ref", "surveillance_enrolment", "enrolment_code"),
            ("tested_on", "text"),
            ("result", "member", specs.SURVEILLANCE_RESULTS, None),
            ("next_due_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "surveillance_referrals",
        "surveillance_referral",
        (
            _CODE,
            ("test_id", "ref", "surveillance_test", "test_code"),
            ("opened_on", "text"),
            ("due_on", "opt_text"),
            ("status", "member", specs.REFERRAL_STATUSES, "open"),
            ("closed_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

PLANT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    *SIMULATION_SECTIONS,
    *LEV_SECTIONS,
    *LUBRICATION_SECTIONS,
    *BULK_GAS_SECTIONS,
    *DEGASSING_SECTIONS,
    *SHELL_ROOM_SECTIONS,
    *SURCHARGE_SECTIONS,
    *CORE_SHOOTER_SECTIONS,
    *SURVEILLANCE_SECTIONS,
)
