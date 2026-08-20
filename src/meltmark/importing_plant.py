"""Bundle import for the plant-floor sections added after the
growth sections, restored by business code."""

from meltmark import specs
from meltmark.bundle_rows import ALLOY_CODE0_FIELD as _ALLOY_CODE0
from meltmark.bundle_rows import ASSET_CODE0_FIELD as _ASSET_CODE0
from meltmark.bundle_rows import INTERVAL_FIELD as _INTERVAL
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, coded_section, event_section
from meltmark.importing_core_health import (
    BOOTH_SECTIONS,
    BRICK_SECTIONS,
    CLIMATE_SECTIONS,
    CORE_SHOOTER_SECTIONS,
    CRIB_SECTIONS,
    DIE_CASTING_SECTIONS,
    EXTINGUISHER_SECTIONS,
    GRINDING_SECTIONS,
    PASS_SECTIONS,
    STEAM_TRAP_SECTIONS,
    SURVEILLANCE_SECTIONS,
    WAX_ROOM_SECTIONS,
)
from meltmark.importing_registers import (
    BLADE_SECTIONS,
    FILTER_SECTIONS,
    FLASK_SECTIONS,
    PPE_SECTIONS,
    ROD_SECTIONS,
    SLING_SECTIONS,
    THERMOGRAPHY_SECTIONS,
    TIP_SECTIONS,
    VESSEL_SECTIONS,
)

SIMULATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "simulation_runs",
        "simulation_run",
        (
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
        ),
    ),
    coded_section(
        "simulation_findings",
        "simulation_finding",
        (
            ("run_id", "ref", "simulation_run", "run_code"),
            ("kind", "member", specs.SIMULATION_FINDING_KINDS, None),
            ("location", "text0"),
            ("severity_bp", "int"),
            ("disposition", "member", specs.SIMULATION_DISPOSITIONS, "open"),
        ),
    ),
    event_section(
        "simulation_actuals",
        "simulation_actual",
        (
            ("run_id", "ref", "simulation_run", "run_code"),
            ("lot_code", "text0"),
            ("quantity", "int"),
            ("scrap_quantity", "int0"),
            ("actual_porosity_bp", "int"),
            ("porosity_error_bp", "int"),
            ("verdict", "member", specs.SIMULATION_VERDICTS, None),
            ("compared_on", "text"),
        ),
    ),
)

LEV_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "lev_hoods",
        "lev_hood",
        (
            ("name", "text"),
            ("area", "text0"),
            ("kind", "member", specs.LEV_HOOD_KINDS, None),
            ("design_velocity_milli_ms", "int"),
            ("duct_diameter_mm", "int0"),
            ("status", "member", specs.LEV_HOOD_STATUSES, "standby"),
        ),
    ),
    coded_section(
        "lev_readings",
        "lev_reading",
        (
            ("hood_id", "ref", "lev_hood", "hood_code"),
            ("read_on", "text"),
            ("face_velocity_milli_ms", "int"),
            ("duct_pressure_pa", "int0"),
            ("verdict", "member", specs.LEV_VERDICTS, None),
        ),
    ),
    coded_section(
        "lev_filter_changes",
        "lev_filter_change",
        (
            ("hood_id", "ref", "lev_hood", "hood_code"),
            ("kind", "member", specs.LEV_FILTER_KINDS, None),
            ("changed_on", "text"),
            ("pressure_drop_pa", "int0"),
            ("cost_cents", "int0"),
        ),
    ),
)

LUBRICATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "lube_points",
        "lube_point",
        (
            ("name", "text"),
            _ASSET_CODE0,
            ("lubricant", "text"),
            ("kind", "member", specs.LUBE_KINDS, None),
            _INTERVAL,
            ("dose_ml", "int0"),
            ("status", "member", specs.LUBE_POINT_STATUSES, "active"),
        ),
    ),
    coded_section(
        "lube_completions",
        "lube_completion",
        (
            ("point_id", "ref", "lube_point", "point_code"),
            ("done_on", "text"),
            ("quantity_ml", "int0"),
            ("condition", "member", specs.LUBE_CONDITIONS, "ok"),
        ),
    ),
)

BULK_GAS_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "gas_tanks",
        "gas_tank",
        (
            ("name", "text"),
            ("gas", "member", specs.BULK_GASES, None),
            ("capacity_litres", "int"),
            ("reorder_litres", "int0"),
            ("status", "member", specs.GAS_TANK_STATUSES, "in_service"),
        ),
    ),
    coded_section(
        "gas_events",
        "gas_event",
        (
            ("tank_id", "ref", "gas_tank", "tank_code"),
            ("kind", "member", specs.GAS_EVENT_KINDS, None),
            ("litres", "int"),
            ("event_on", "text"),
            ("cost_cents", "int0"),
        ),
    ),
)

# Shot-blast sections, consolidated here from their own module:
# machines, runs with derived profile verdicts, media top-ups.
BLAST_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "blast_machines",
        "blast_machine",
        (
            ("name", "text"),
            ("kind", "member", specs.BLAST_MACHINE_KINDS, None),
            ("status", "member", specs.BLAST_MACHINE_STATUSES, "standby"),
            ("media_kind", "member", specs.MEDIA_KINDS, None),
            ("media_size_milli_mm", "int"),
            ("wheel_kw_milli", "int0"),
            ("profile_min_milli_mm", "int0"),
            ("profile_max_milli_mm", "int0"),
        ),
    ),
    event_section(
        "blast_runs",
        "blast_run",
        (
            ("machine_id", "ref", "blast_machine", "machine_code"),
            _PART,
            ("quantity", "int"),
            ("run_on", "text"),
            ("minutes", "int"),
            ("grade", "member", specs.CLEANLINESS_GRADES, None),
            ("profile_milli_mm", "int0"),
            ("verdict", "text"),
        ),
    ),
    coded_section(
        "media_topups",
        "media_topup",
        (
            ("machine_id", "ref", "blast_machine", "machine_code"),
            ("topped_on", "text"),
            ("kg", "int"),
            ("cost_cents", "int0"),
        ),
    ),
)

DEGASSING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "degassers",
        "degasser",
        (
            ("name", "text"),
            ("kind", "member", specs.DEGASSER_KINDS, None),
            ("rotor_rpm", "int0"),
            ("hydrogen_limit_milli", "int"),
            ("status", "member", specs.DEGASSER_STATUSES, "available"),
        ),
    ),
    coded_section(
        "degas_treatments",
        "degas_treatment",
        (
            ("degasser_id", "ref", "degasser", "degasser_code"),
            ("heat_code", "text0"),
            _ALLOY_CODE0,
            ("minutes", "int"),
            ("hydrogen_before_milli", "int"),
            ("hydrogen_after_milli", "int"),
            ("verdict", "member", specs.DEGAS_VERDICTS, None),
            ("treated_on", "text"),
        ),
    ),
)

SHELL_ROOM_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "shell_builds",
        "shell_build",
        (
            _PART,
            ("pattern_code", "text0"),
            ("target_layers", "int"),
            ("status", "member", specs.SHELL_BUILD_STATUSES, "building"),
            ("started_on", "text"),
        ),
    ),
    coded_section(
        "shell_layers",
        "shell_layer",
        (
            ("build_id", "ref", "shell_build", "build_code"),
            ("layer_no", "int"),
            ("kind", "member", specs.SHELL_LAYER_KINDS, None),
            ("slurry", "text0"),
            ("stucco", "text0"),
            ("dried_minutes", "int0"),
            ("applied_on", "text"),
        ),
    ),
)

SURCHARGE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "surcharge_indexes",
        "surcharge_index",
        (
            ("name", "text"),
            ("metal", "member", specs.SURCHARGE_METALS, None),
            ("base_cents_per_kg", "int"),
            ("status", "member", specs.SURCHARGE_INDEX_STATUSES, "active"),
        ),
    ),
    coded_section(
        "surcharge_points",
        "surcharge_point",
        (
            ("index_id", "ref", "surcharge_index", "index_code"),
            ("period", "text"),
            ("value_cents_per_kg", "int"),
        ),
    ),
)

# Coating-line sections, consolidated here from their own module:
# lines, runs with derived film/cure verdicts, and material use.
COATING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "coating_lines",
        "coating_line",
        (
            ("name", "text"),
            ("kind", "member", specs.COATING_KINDS, None),
            ("status", "member", specs.COATING_LINE_STATUSES, "standby"),
            ("film_min_micron", "int"),
            ("film_max_micron", "int"),
            ("cure_min_c", "int0"),
            ("cure_max_c", "int0"),
        ),
    ),
    event_section(
        "coating_runs",
        "coating_run",
        (
            ("line_id", "ref", "coating_line", "line_code"),
            _PART,
            ("quantity", "int"),
            ("run_on", "text"),
            ("film_micron", "int"),
            ("cure_temp_c", "int0"),
            ("verdict", "member", specs.COATING_VERDICTS, None),
        ),
    ),
    coded_section(
        "coating_materials",
        "coating_material",
        (
            ("line_id", "ref", "coating_line", "line_code"),
            ("used_on", "text"),
            ("kg", "int"),
            ("cost_cents", "int0"),
        ),
    ),
)

# Fettling-cell sections, consolidated here from their own
# module: cells, wheel checks, and shift output.
FETTLING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "fettling_cells",
        "fettling_cell",
        (
            ("name", "text"),
            ("status", "member", specs.FETTLING_CELL_STATUSES, "standby"),
            ("wheel_kind", "member", specs.WHEEL_KINDS, None),
            ("wheel_diameter_min_mm", "int"),
            ("extraction_min_milli_ms", "int"),
        ),
    ),
    event_section(
        "wheel_checks",
        "wheel_check",
        (
            ("cell_id", "ref", "fettling_cell", "cell_code"),
            ("checked_on", "text"),
            ("wheel_diameter_mm", "int"),
            ("extraction_milli_ms", "int0"),
            ("result", "member", specs.WHEEL_CHECK_RESULTS, None),
        ),
    ),
    event_section(
        "fettling_shifts",
        "fettling_shift",
        (
            ("cell_id", "ref", "fettling_cell", "cell_code"),
            _PART,
            ("quantity", "int"),
            ("minutes", "int"),
            ("worked_on", "text"),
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
    *CRIB_SECTIONS,
    *WAX_ROOM_SECTIONS,
    *DIE_CASTING_SECTIONS,
    *GRINDING_SECTIONS,
    *PASS_SECTIONS,
    *CLIMATE_SECTIONS,
    *BRICK_SECTIONS,
    *BOOTH_SECTIONS,
    *EXTINGUISHER_SECTIONS,
    *STEAM_TRAP_SECTIONS,
    *VESSEL_SECTIONS,
    *THERMOGRAPHY_SECTIONS,
    *BLADE_SECTIONS,
    *FLASK_SECTIONS,
    *FILTER_SECTIONS,
    *PPE_SECTIONS,
    *SLING_SECTIONS,
    *TIP_SECTIONS,
    *ROD_SECTIONS,
)
