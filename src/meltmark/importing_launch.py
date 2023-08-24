"""Bundle import for launch and improvement sections. Recorded state
is restored by business code: a programme keeps its phase, a waived
deliverable stays waived, and no gate decision is re-applied."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Field, Handler, recorded_section

_PROGRAMME_REF: Field = ("programme_id", "ref", "apqp_programme", "programme_code")
_OWNER_FIELD: Field = ("owner", "text0")
_DUE_FIELD: Field = ("due_on", "opt_text")
_EVIDENCE_FIELD: Field = ("evidence", "text0")

APQP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "apqp_programmes",
        "apqp_programme",
        (
            _CODE,
            _PART,
            ("revision", "text0"),
            ("customer_code", "text"),
            ("title", "text"),
            ("phase", "member", specs.APQP_PHASES, "planning"),
            ("status", "member", specs.APQP_STATUSES, "active"),
            _OWNER_FIELD,
            ("sop_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "apqp_deliverables",
        "apqp_deliverable",
        (
            _CODE,
            _PROGRAMME_REF,
            ("phase", "member", specs.APQP_PHASES, None),
            ("title", "text"),
            _OWNER_FIELD,
            _DUE_FIELD,
            ("status", "member", specs.DELIVERABLE_STATUSES, "pending"),
            _EVIDENCE_FIELD,
            ("completed_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "apqp_gates",
        "apqp_gate",
        (
            _CODE,
            _PROGRAMME_REF,
            ("phase", "member", specs.APQP_PHASES, None),
            ("decision", "member", specs.GATE_DECISIONS, None),
            ("reviewer", "text"),
            ("reviewed_on", "text"),
            ("conditions", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "apqp_milestones",
        "apqp_milestone",
        (
            _CODE,
            _PROGRAMME_REF,
            ("title", "text"),
            ("planned_on", "text"),
            ("forecast_on", "opt_text"),
            ("actual_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "launch_readiness_items",
        "launch_readiness_item",
        (
            _CODE,
            _PROGRAMME_REF,
            ("area", "member", specs.READINESS_AREAS, None),
            ("title", "text"),
            _OWNER_FIELD,
            _DUE_FIELD,
            ("status", "member", specs.READINESS_STATUSES, "open"),
            _EVIDENCE_FIELD,
            ("closed_on", "opt_text"),
            _ACTOR,
        ),
    ),
)


QUALITY_COST_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "quality_cost_entries",
        "quality_cost_entry",
        (
            _CODE,
            ("category", "member", specs.COQ_CATEGORIES, None),
            ("subcategory", "member", specs.COQ_SUBCATEGORIES, "other"),
            ("amount_cents", "int"),
            ("incurred_on", "text"),
            ("customer_code", "text0"),
            _PART,
            ("source_ref", "text0"),
            ("notes", "text0"),
            ("status", "member", specs.COQ_ENTRY_STATUSES, "recorded"),
            ("void_reason", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "quality_cost_targets",
        "quality_cost_target",
        (
            _CODE,
            ("period", "text"),
            ("category", "member", specs.COQ_CATEGORIES, None),
            ("target_cents", "int"),
            _ACTOR,
        ),
    ),
)


ENERGY_MGMT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "energy_budgets",
        "energy_budget",
        (
            _CODE,
            ("asset_kind", "member", specs.ASSET_KINDS, None),
            ("asset_code", "text"),
            ("period", "text"),
            ("budget_milli_kwh", "int"),
            ("target_milli_kwh_per_tonne", "opt_int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "energy_reviews",
        "energy_review",
        (
            _CODE,
            ("period", "text"),
            ("reviewer", "text"),
            ("reviewed_on", "text"),
            ("summary", "text0"),
            ("status", "member", specs.ENERGY_REVIEW_STATUSES, "open"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "energy_review_actions",
        "energy_review_action",
        (
            _CODE,
            ("review_id", "ref", "energy_review", "review_code"),
            ("title", "text"),
            _OWNER_FIELD,
            _DUE_FIELD,
            ("status", "member", specs.ENERGY_ACTION_STATUSES, "open"),
            _EVIDENCE_FIELD,
            ("saving_milli_kwh", "opt_int"),
            _ACTOR,
        ),
    ),
)
