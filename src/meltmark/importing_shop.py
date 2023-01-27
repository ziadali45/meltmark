"""Bundle import for pattern shop, core shop, campaigns, SPC, cycle
counts and cost sections. Recorded state is restored by business code
without re-applying effects: a failed inspection's maintenance status,
a count adjustment's inventory change and a campaign's lining wear are
already recorded on the rows they touched."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Field, Handler, recorded_handler

# References several shop sections share, declared once.
_TOOLING_REF: Field = ("tooling_id", "ref", "tooling", "tooling_code")
_CAMPAIGN_REF: Field = ("campaign_id", "ref", "furnace_campaign", "campaign_code")
_MOLD_REF: Field = ("mold_id", "ref", "mold", "mold_code")
_ALLOY_REF: Field = ("alloy_id", "opt_ref", "alloy", "alloy_code")
_ACTIVE_STANDARD: Field = ("status", "member", specs.STANDARD_COST_STATUSES, "active")

PATTERN_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "tooling_profiles",
        recorded_handler(
            "tooling_profiles",
            "tooling_profile",
            (
                _TOOLING_REF,
                ("storage_location", "text0"),
                ("purchase_cost_cents", "int0"),
                ("expected_castings", "opt_int"),
                ("acquired_on", "opt_text"),
                _NOTES,
            ),
            audit_field="tooling_code",
            created=False,
        ),
    ),
    (
        "tooling_inspections",
        recorded_handler(
            "tooling_inspections",
            "tooling_inspection",
            (
                _CODE,
                _TOOLING_REF,
                ("kind", "member", specs.TOOLING_INSPECTION_KINDS, None),
                ("result", "member", specs.TOOLING_INSPECTION_RESULTS, None),
                ("inspected_on", "text"),
                ("next_due_on", "opt_text"),
                ("inspector", "text0"),
                _NOTES,
            ),
        ),
    ),
    (
        "tooling_repairs",
        recorded_handler(
            "tooling_repairs",
            "tooling_repair",
            (
                _CODE,
                _TOOLING_REF,
                ("description", "text"),
                ("cost_cents", "int0"),
                ("status", "member", specs.TOOLING_REPAIR_STATUSES, "open"),
                ("started_on", "text"),
                ("completed_on", "opt_text"),
                ("vendor", "text0"),
            ),
        ),
    ),
    (
        "tooling_dimensions",
        recorded_handler(
            "tooling_dimensions",
            "tooling_dimension",
            (
                _TOOLING_REF,
                ("name", "text"),
                ("nominal_um", "int"),
                ("tolerance_um", "int"),
            ),
            nested_specs=(
                (
                    "readings",
                    "tooling_dimension_reading",
                    "dimension_id",
                    (
                        _CODE,
                        ("measured_um", "int"),
                        ("verdict", "member", ("pass", "fail"), None),
                        _ACTOR,
                        ("measured_on", "text"),
                    ),
                ),
            ),
            created=False,
            audit_field="tooling_code",
        ),
    ),
    (
        "tooling_usage",
        recorded_handler(
            "tooling_usage",
            "tooling_usage",
            (
                _CODE,
                _TOOLING_REF,
                ("mold_id", "opt_ref", "mold", "mold_code"),
                ("castings", "int"),
                ("used_on", "text"),
                _ACTOR,
                _NOTES,
            ),
        ),
    ),
)


CORE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "core_machines",
        recorded_handler(
            "core_machines",
            "core_machine",
            (
                _CODE,
                ("name", "text"),
                ("kind", "member", specs.CORE_MACHINE_KINDS, None),
                ("status", "member", specs.CORE_MACHINE_STATUSES, "available"),
                ("capacity_per_hour", "int0"),
            ),
        ),
    ),
    (
        "core_recipes",
        recorded_handler(
            "core_recipes",
            "core_recipe",
            (
                _CODE,
                ("name", "text"),
                ("binder_kind", "member", specs.BINDER_KINDS, None),
                ("binder_bp", "int"),
                ("moisture_bp", "int0"),
                ("cure_temp_c", "opt_int"),
                ("cure_minutes", "opt_int"),
                ("status", "member", specs.CORE_RECIPE_STATUSES, "active"),
            ),
        ),
    ),
    (
        "core_production",
        recorded_handler(
            "core_production",
            "core_production",
            (
                _CODE,
                ("machine_id", "opt_ref", "core_machine", "machine_code"),
                ("recipe_id", "opt_ref", "core_recipe", "recipe_code"),
                ("core_box_id", "opt_ref", "tooling", "core_box_code"),
                ("part_number", "text"),
                ("quantity_good", "int"),
                ("quantity_scrap", "int0"),
                ("sand_g", "int0"),
                ("produced_on", "text"),
                _ACTOR,
            ),
            nested_specs=(
                (
                    "defects",
                    "core_defect",
                    "production_id",
                    (
                        _CODE,
                        ("reason", "member", specs.CORE_DEFECT_REASONS, None),
                        ("quantity", "int"),
                        _NOTES,
                    ),
                ),
            ),
        ),
    ),
    (
        "core_issues",
        recorded_handler(
            "core_issues",
            "core_issue",
            (
                _CODE,
                ("part_number", "text"),
                _MOLD_REF,
                ("quantity", "int"),
                ("issued_on", "text"),
                _ACTOR,
            ),
        ),
    ),
    (
        "core_assembly_checks",
        recorded_handler(
            "core_assembly_checks",
            "core_assembly_check",
            (
                _CODE,
                _MOLD_REF,
                ("part_number", "text0"),
                ("required_cores", "int"),
                ("found_cores", "int"),
                ("verdict", "member", ("pass", "fail"), None),
                ("checked_on", "text"),
                ("notes", "text0"),
                _ACTOR,
            ),
        ),
    ),
)


CAMPAIGN_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "refractory_materials",
        recorded_handler(
            "refractory_materials",
            "refractory_material",
            (
                _CODE,
                ("name", "text"),
                ("kind", "member", specs.REFRACTORY_KINDS, None),
                ("cost_cents_per_kg", "int0"),
                ("status", "member", specs.REFRACTORY_STATUSES, "active"),
            ),
        ),
    ),
    (
        "furnace_campaigns",
        recorded_handler(
            "furnace_campaigns",
            "furnace_campaign",
            (
                _CODE,
                ("furnace_id", "ref", "furnace", "furnace_code"),
                ("status", "member", specs.CAMPAIGN_STATUSES, "active"),
                ("started_on", "text"),
                ("ended_on", "opt_text"),
                ("end_reason", "opt_member", specs.CAMPAIGN_END_REASONS),
                ("start_lining_heats", "int0"),
                ("end_lining_heats", "opt_int"),
                ("heat_limit", "opt_int"),
                ("min_thickness_tenth_mm", "opt_int"),
                ("max_days", "opt_int"),
                _NOTES,
            ),
        ),
    ),
    (
        "refractory_consumption",
        recorded_handler(
            "refractory_consumption",
            "refractory_consumption",
            (
                _CODE,
                _CAMPAIGN_REF,
                ("material_id", "ref", "refractory_material", "material_code"),
                ("use_kind", "member", specs.REFRACTORY_USE_KINDS, None),
                ("mass_g", "int"),
                ("cost_cents", "int0"),
                ("used_on", "text"),
                _ACTOR,
            ),
        ),
    ),
    (
        "lining_readings",
        recorded_handler(
            "lining_readings",
            "lining_reading",
            (
                _CODE,
                _CAMPAIGN_REF,
                ("location", "member", specs.LINING_LOCATIONS, None),
                ("thickness_tenth_mm", "int"),
                ("measured_on", "text"),
                _NOTES,
                _ACTOR,
            ),
        ),
    ),
    (
        "power_readings",
        recorded_handler(
            "power_readings",
            "power_reading",
            (
                _CODE,
                ("furnace_id", "ref", "furnace", "furnace_code"),
                ("heat_id", "opt_ref", "heat", "heat_code"),
                ("kind", "member", specs.POWER_READING_KINDS, None),
                ("voltage_v", "opt_int"),
                ("current_tenth_a", "opt_int"),
                ("power_tenth_kw", "opt_int"),
                ("frequency_hz", "opt_int"),
                ("recorded_at", "text"),
                _NOTES,
                _ACTOR,
            ),
        ),
    ),
)


SPC_COUNT_COST_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "spc_series",
        recorded_handler(
            "spc_series",
            "spc_series",
            (
                _CODE,
                ("name", "text"),
                ("kind", "member", specs.SPC_KINDS, None),
                _ALLOY_REF,
                ("part_number", "text0"),
                ("unit", "text0"),
                ("lsl_milli", "opt_int"),
                ("usl_milli", "opt_int"),
                ("target_milli", "opt_int"),
                ("status", "member", specs.SPC_STATUSES, "active"),
            ),
            nested_specs=(
                (
                    "points",
                    "spc_point",
                    "series_id",
                    (
                        _CODE,
                        ("value_milli", "int"),
                        ("measured_at", "text"),
                        ("source_ref", "text0"),
                        _ACTOR,
                    ),
                ),
            ),
        ),
    ),
    (
        "count_sessions",
        recorded_handler(
            "count_sessions",
            "count_session",
            (
                _CODE,
                ("kind", "member", specs.COUNT_KINDS, None),
                ("status", "member", specs.COUNT_SESSION_STATUSES, "scheduled"),
                ("scheduled_on", "text"),
                ("counted_by", "text0"),
                _NOTES,
                ("closed_at", "opt_text"),
            ),
            nested_specs=(
                (
                    "lines",
                    "count_line",
                    "session_id",
                    (
                        ("item_kind", "member", specs.COUNT_ITEM_KINDS, None),
                        ("item_code", "text"),
                        ("expected_qty", "int"),
                        ("counted_qty", "opt_int"),
                        ("unit", "text0"),
                        ("status", "member", specs.COUNT_LINE_STATUSES, "pending"),
                        ("investigation", "text0"),
                        ("approved_by", "text0"),
                    ),
                ),
            ),
        ),
    ),
    (
        "inventory_adjustments",
        recorded_handler(
            "inventory_adjustments",
            "inventory_adjustment",
            (
                _CODE,
                ("item_kind", "member", specs.COUNT_ITEM_KINDS, None),
                ("item_code", "text"),
                ("delta_qty", "int"),
                ("reason", "text"),
                ("approved_by", "text"),
                _ACTOR,
            ),
        ),
    ),
    (
        "standard_costs",
        recorded_handler(
            "standard_costs",
            "standard_cost",
            (
                _CODE,
                ("part_number", "text"),
                _ALLOY_REF,
                ("material_cents", "int0"),
                ("sand_cents", "int0"),
                ("lab_cents", "int0"),
                ("labour_cents", "int0"),
                ("energy_cents", "int0"),
                ("tooling_cents", "int0"),
                ("overhead_bp", "int0"),
                _ACTIVE_STANDARD,
            ),
        ),
    ),
    (
        "cost_rates",
        recorded_handler(
            "cost_rates",
            "cost_rates",
            (_CODE, ("lab_reading_cents", "int0"), ("overhead_bp", "int0"), _ACTIVE_STANDARD),
        ),
    ),
    (
        "count_schedules",
        recorded_handler(
            "count_schedules",
            "count_schedule",
            (
                ("status", "member", ("active", "paused"), "active"),
                _CODE,
                _ACTOR,
                _NOTES,
                ("item_kind", "member", specs.COUNT_KINDS, None),
                ("next_due_on", "text"),
                ("interval_days", "int"),
                ("last_session_code", "opt_text"),
            ),
        ),
    ),
)
