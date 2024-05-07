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
