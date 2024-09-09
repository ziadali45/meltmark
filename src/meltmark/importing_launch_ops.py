"""Bundle import sections for shift handover and carbon accounting,
split from importing_launch.py to keep both files reviewable."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import Handler, recorded_section

HANDOVER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "shift_handovers",
        "shift_handover",
        (
            _CODE,
            ("shift_on", "text"),
            ("outgoing_shift", "text"),
            ("incoming_shift", "text"),
            ("outgoing_lead", "text0"),
            ("incoming_lead", "text0"),
            ("status", "member", specs.HANDOVER_STATUSES, "open"),
            ("acknowledged_on", "opt_text"),
            ("closed_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "handover_items",
        "handover_item",
        (
            _CODE,
            ("handover_id", "ref", "shift_handover", "handover_code"),
            ("area", "member", specs.HANDOVER_AREAS, None),
            ("severity", "member", specs.HANDOVER_SEVERITIES, "info"),
            ("title", "text"),
            ("detail", "text0"),
            ("status", "member", specs.HANDOVER_ITEM_STATUSES, "open"),
            ("carried_to_code", "text0"),
            ("resolution", "text0"),
            _ACTOR,
        ),
    ),
)


CARBON_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "emission_factors",
        "emission_factor",
        (
            _CODE,
            ("asset_kind", "member", specs.ASSET_KINDS, None),
            ("source_kind", "member", specs.CARBON_SOURCES, None),
            ("factor_g_per_kwh", "int"),
            ("effective_from", "text"),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "carbon_targets",
        "carbon_target",
        (
            _CODE,
            ("period", "text"),
            ("target_kg_per_tonne", "int"),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
)


REFRACTORY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lining_campaigns",
        "lining_campaign",
        (
            _CODE,
            ("asset_kind", "member", specs.LINING_ASSET_KINDS, None),
            ("asset_code", "text"),
            ("material", "member", specs.LINING_MATERIALS, None),
            ("installed_on", "text"),
            ("ended_on", "opt_text"),
            ("rated_heats", "int"),
            ("heats_at_install", "int"),
            ("min_thickness_mm", "int"),
            ("initial_thickness_mm", "int"),
            ("status", "member", specs.LINING_CAMPAIGN_STATUSES, "active"),
            ("end_reason", "text0"),
            ("install_cost_cents", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "lining_wear_checks",
        "lining_wear_check",
        (
            _CODE,
            ("campaign_id", "ref", "lining_campaign", "campaign_code"),
            ("zone", "member", specs.WEAR_ZONES, None),
            ("checked_on", "text"),
            ("thickness_mm", "int"),
            ("heats_at_check", "int"),
            ("inspector", "text0"),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "lining_patches",
        "lining_patch",
        (
            _CODE,
            ("campaign_id", "ref", "lining_campaign", "campaign_code"),
            ("patch_kind", "member", specs.PATCH_KINDS, None),
            ("patched_on", "text"),
            ("zone", "member", specs.WEAR_ZONES, None),
            ("material_kg", "int"),
            ("life_extension_heats", "int"),
            ("cost_cents", "int"),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
)


VALIDATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "validation_protocols",
        "validation_protocol",
        (
            _CODE,
            ("process_name", "text"),
            ("validation_kind", "member", specs.VALIDATION_KINDS, None),
            ("part_number", "text0"),
            ("asset_code", "text0"),
            ("status", "member", specs.VALIDATION_STATUSES, "draft"),
            ("approved_on", "opt_text"),
            ("expires_on", "opt_text"),
            ("approver", "text0"),
            ("supersedes_code", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "validation_criteria",
        "validation_criterion",
        (
            _CODE,
            ("protocol_id", "ref", "validation_protocol", "protocol_code"),
            ("criterion_name", "text"),
            ("criterion_kind", "member", specs.CRITERION_KINDS, None),
            ("limit_low", "opt_int"),
            ("limit_high", "opt_int"),
            ("unit", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "validation_runs",
        "validation_run",
        (
            _CODE,
            ("protocol_id", "ref", "validation_protocol", "protocol_code"),
            ("run_on", "text"),
            ("operator", "text0"),
            ("result", "member", specs.VALIDATION_RUN_RESULTS, None),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "validation_measurements",
        "validation_measurement",
        (
            _CODE,
            ("run_id", "ref", "validation_run", "run_code"),
            ("criterion_name", "text"),
            ("measured_value", "int"),
            ("passed", "int"),
            _ACTOR,
        ),
    ),
)
