"""Bundle import for melt-planning sections: heat sequence plans
and charge optimisation plans, restored by business code."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

SEQUENCE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "sequence_plans",
        "sequence_plan",
        (
            _CODE,
            ("furnace_code", "text"),
            ("planned_on", "text"),
            ("status", "member", specs.SEQUENCE_STATUSES, "draft"),
            ("start_minute", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "sequence_steps",
        "sequence_step",
        (
            _CODE,
            ("plan_id", "ref", "sequence_plan", "plan_code"),
            ("position", "int"),
            ("heat_code", "text"),
            ("alloy_family", "member", specs.ALLOY_FAMILIES, None),
            ("charge_kg", "int"),
            ("melt_minutes", "int"),
            ("due_minute", "int"),
            ("status", "member", specs.SEQUENCE_STEP_STATUSES, "planned"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "changeover_rules",
        "changeover_rule",
        (
            _CODE,
            ("from_family", "member", specs.ALLOY_FAMILIES, None),
            ("to_family", "member", specs.ALLOY_FAMILIES, None),
            ("minutes", "int"),
            ("flush_kg", "int0"),
            _ACTOR,
        ),
    ),
)


CHARGE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "charge_plans",
        "charge_plan",
        (
            _CODE,
            ("alloy_code", "text"),
            ("element", "text"),
            ("total_kg", "int"),
            ("min_bp", "int"),
            ("max_bp", "int"),
            ("status", "member", specs.CHARGE_PLAN_STATUSES, "draft"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "charge_candidates",
        "charge_candidate",
        (
            _CODE,
            ("plan_id", "ref", "charge_plan", "plan_code"),
            ("material", "text"),
            ("cost_cents_per_kg", "int"),
            ("element_bp", "int"),
            ("available_kg", "int"),
            ("carbon_milli_kg_per_kg", "int0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "charge_blends",
        "charge_blend",
        (
            _CODE,
            ("plan_id", "ref", "charge_plan", "plan_code"),
            ("candidate_code", "text"),
            ("kg", "int"),
            _ACTOR,
        ),
    ),
)
