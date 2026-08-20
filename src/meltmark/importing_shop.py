"""Bundle import for pattern shop, core shop, campaigns, SPC, cycle
counts and cost sections. Recorded state is restored by business code
without re-applying effects: a failed inspection's maintenance status,
a count adjustment's inventory change and a campaign's lining wear are
already recorded on the rows they touched."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import APPROVED_BY_FIELD as _APPROVED_BY
from meltmark.bundle_rows import CLOSED_AT_FIELD as _CLOSED_AT
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import COMPLETED_FIELD as _COMPLETED
from meltmark.bundle_rows import COST_PER_KG_FIELD as _COST_PER_KG
from meltmark.bundle_rows import DESCRIPTION_FIELD as _DESCRIPTION
from meltmark.bundle_rows import INSPECTED_FIELD as _INSPECTED
from meltmark.bundle_rows import INTERVAL_FIELD as _INTERVAL
from meltmark.bundle_rows import MEASURED_FIELD as _MEASURED
from meltmark.bundle_rows import MOLD_FIELD as _MOLD_REF
from meltmark.bundle_rows import NEXT_DUE_FIELD as _NEXT_DUE
from meltmark.bundle_rows import NEXT_DUE_TEXT_FIELD as _NEXT_DUE_TEXT
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import OPT_ALLOY_FIELD as _ALLOY_REF
from meltmark.bundle_rows import OPT_HEAT_FIELD as _OPT_HEAT
from meltmark.bundle_rows import OPT_MOLD_FIELD as _OPT_MOLD
from meltmark.bundle_rows import PART0_FIELD as _PART0
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import QUANTITY_GOOD_FIELD as _QUANTITY_GOOD
from meltmark.bundle_rows import RECORDED_AT_FIELD as _RECORDED_AT
from meltmark.bundle_rows import Field, Handler, recorded_section

# References several shop sections share, declared once.
_TOOLING_REF: Field = ("tooling_id", "ref", "tooling", "tooling_code")
_CAMPAIGN_REF: Field = ("campaign_id", "ref", "furnace_campaign", "campaign_code")
_ACTIVE_STANDARD: Field = ("status", "member", specs.STANDARD_COST_STATUSES, "active")

PATTERN_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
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
    recorded_section(
        "tooling_inspections",
        "tooling_inspection",
        (
            _CODE,
            _TOOLING_REF,
            ("kind", "member", specs.TOOLING_INSPECTION_KINDS, None),
            ("result", "member", specs.TOOLING_INSPECTION_RESULTS, None),
            _INSPECTED,
            _NEXT_DUE,
            ("inspector", "text0"),
            _NOTES,
        ),
    ),
    recorded_section(
        "tooling_repairs",
        "tooling_repair",
        (
            _CODE,
            _TOOLING_REF,
            _DESCRIPTION,
            ("cost_cents", "int0"),
            ("status", "member", specs.TOOLING_REPAIR_STATUSES, "open"),
            ("started_on", "text"),
            _COMPLETED,
            ("vendor", "text0"),
        ),
    ),
    recorded_section(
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
                    _MEASURED,
                ),
            ),
        ),
        created=False,
        audit_field="tooling_code",
    ),
    recorded_section(
        "tooling_usage",
        "tooling_usage",
        (
            _CODE,
            _TOOLING_REF,
            _OPT_MOLD,
            ("castings", "int"),
            ("used_on", "text"),
            _ACTOR,
            _NOTES,
        ),
    ),
)


CORE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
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
    recorded_section(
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
    recorded_section(
        "core_production",
        "core_production",
        (
            _CODE,
            ("machine_id", "opt_ref", "core_machine", "machine_code"),
            ("recipe_id", "opt_ref", "core_recipe", "recipe_code"),
            ("core_box_id", "opt_ref", "tooling", "core_box_code"),
            _PART,
            _QUANTITY_GOOD,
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
    recorded_section(
        "core_issues",
        "core_issue",
        (
            _CODE,
            _PART,
            _MOLD_REF,
            ("quantity", "int"),
            ("issued_on", "text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "core_assembly_checks",
        "core_assembly_check",
        (
            _CODE,
            _MOLD_REF,
            _PART0,
            ("required_cores", "int"),
            ("found_cores", "int"),
            ("verdict", "member", ("pass", "fail"), None),
            ("checked_on", "text"),
            ("notes", "text0"),
            _ACTOR,
        ),
    ),
)


CAMPAIGN_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "refractory_materials",
        "refractory_material",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.REFRACTORY_KINDS, None),
            _COST_PER_KG,
            ("status", "member", specs.REFRACTORY_STATUSES, "active"),
        ),
    ),
    recorded_section(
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
    recorded_section(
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
    recorded_section(
        "lining_readings",
        "lining_reading",
        (
            _CODE,
            _CAMPAIGN_REF,
            ("location", "member", specs.LINING_LOCATIONS, None),
            ("thickness_tenth_mm", "int"),
            _MEASURED,
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "power_readings",
        "power_reading",
        (
            _CODE,
            ("furnace_id", "ref", "furnace", "furnace_code"),
            _OPT_HEAT,
            ("kind", "member", specs.POWER_READING_KINDS, None),
            ("voltage_v", "opt_int"),
            ("current_tenth_a", "opt_int"),
            ("power_tenth_kw", "opt_int"),
            ("frequency_hz", "opt_int"),
            _RECORDED_AT,
            _NOTES,
            _ACTOR,
        ),
    ),
)


SPC_COUNT_COST_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "spc_series",
        "spc_series",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.SPC_KINDS, None),
            _ALLOY_REF,
            _PART0,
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
    recorded_section(
        "count_sessions",
        "count_session",
        (
            _CODE,
            ("kind", "member", specs.COUNT_KINDS, None),
            ("status", "member", specs.COUNT_SESSION_STATUSES, "scheduled"),
            ("scheduled_on", "text"),
            ("counted_by", "text0"),
            _NOTES,
            _CLOSED_AT,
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
                    _APPROVED_BY,
                ),
            ),
        ),
    ),
    recorded_section(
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
    recorded_section(
        "standard_costs",
        "standard_cost",
        (
            _CODE,
            _PART,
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
    recorded_section(
        "cost_rates",
        "cost_rates",
        (_CODE, ("lab_reading_cents", "int0"), ("overhead_bp", "int0"), _ACTIVE_STANDARD),
    ),
    recorded_section(
        "count_schedules",
        "count_schedule",
        (
            ("status", "member", ("active", "paused"), "active"),
            _CODE,
            _ACTOR,
            _NOTES,
            ("item_kind", "member", specs.COUNT_KINDS, None),
            _NEXT_DUE_TEXT,
            _INTERVAL,
            ("last_session_code", "opt_text"),
        ),
    ),
)
