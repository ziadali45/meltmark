"""Bundle import for launch and improvement sections. Recorded state
is restored by business code: a programme keeps its phase, a waived
deliverable stays waived, and no gate decision is re-applied."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import AMOUNT_FIELD as _AMOUNT
from meltmark.bundle_rows import ASSET_CODE0_FIELD as _ASSET_CODE0
from meltmark.bundle_rows import CLOSED_FIELD as _CLOSED
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import COMPLETED_FIELD as _COMPLETED
from meltmark.bundle_rows import CUSTOMER_CODE0_FIELD as _CUSTOMER_CODE0
from meltmark.bundle_rows import CUSTOMER_CODE_FIELD as _CUSTOMER_CODE
from meltmark.bundle_rows import CUSTOMER_FIELD as _CUSTOMER
from meltmark.bundle_rows import DESCRIPTION_FIELD as _DESCRIPTION
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import REVIEWED_FIELD as _REVIEWED
from meltmark.bundle_rows import SUPPLIER_FIELD as _SUPPLIER
from meltmark.bundle_rows import SURVEYED_FIELD as _SURVEYED
from meltmark.bundle_rows import Field, Handler, recorded_section
from meltmark.importing_launch_ops import (
    CARBON_SECTIONS,
    HANDOVER_SECTIONS,
    REFRACTORY_SECTIONS,
    VALIDATION_SECTIONS,
)

__all__ = [
    "CARBON_SECTIONS",
    "HANDOVER_SECTIONS",
    "REFRACTORY_SECTIONS",
    "VALIDATION_SECTIONS",
]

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
            _CUSTOMER_CODE,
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
            _COMPLETED,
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
            _REVIEWED,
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
            _CLOSED,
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
            _AMOUNT,
            ("incurred_on", "text"),
            _CUSTOMER_CODE0,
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
            _REVIEWED,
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


_SUPPLIER_REF: Field = _SUPPLIER

SUPPLIER_DEV_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "supplier_development_plans",
        "supplier_development_plan",
        (
            _CODE,
            _SUPPLIER_REF,
            ("title", "text"),
            ("objective", "text0"),
            ("status", "member", specs.DEVELOPMENT_PLAN_STATUSES, "draft"),
            _OWNER_FIELD,
            ("started_on", "opt_text"),
            ("target_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "supplier_visits",
        "supplier_visit",
        (
            _CODE,
            _SUPPLIER_REF,
            ("visited_on", "text"),
            ("visitor", "text"),
            ("purpose", "member", specs.VISIT_PURPOSES, None),
            ("outcome", "member", specs.VISIT_OUTCOMES, None),
            ("findings", "text0"),
            ("next_visit_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "supplier_improvement_projects",
        "supplier_improvement_project",
        (
            _CODE,
            _SUPPLIER_REF,
            ("plan_id", "opt_ref", "supplier_development_plan", "plan_code"),
            ("title", "text"),
            ("baseline", "text0"),
            ("target", "text0"),
            ("status", "member", specs.IMPROVEMENT_STATUSES, "open"),
            _OWNER_FIELD,
            _DUE_FIELD,
            ("result", "text0"),
            _COMPLETED,
            _ACTOR,
        ),
    ),
    recorded_section(
        "supplier_phase_outs",
        "supplier_phase_out",
        (
            _CODE,
            _SUPPLIER_REF,
            ("reason", "member", specs.PHASE_OUT_REASONS, None),
            ("notice_on", "opt_text"),
            ("last_order_on", "opt_text"),
            ("replacement_supplier_code", "text0"),
            ("stock_cover_days", "opt_int"),
            ("status", "member", specs.PHASE_OUT_STATUSES, "planned"),
            ("notes", "text0"),
            _ACTOR,
        ),
    ),
)


PLANNING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "charge_profiles",
        "charge_profile",
        (
            _CODE,
            _PART,
            ("charge_g_per_casting", "int"),
            ("yield_bp", "int"),
            ("cores_per_casting", "int0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "charge_profile_lines",
        "charge_profile_line",
        (
            _CODE,
            ("profile_id", "ref", "charge_profile", "profile_code"),
            ("material_kind", "member", specs.MATERIAL_KINDS, None),
            ("share_bp", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "mrp_runs",
        "mrp_run",
        (
            _CODE,
            ("horizon_days", "int"),
            ("run_on", "text"),
            ("status", "member", specs.MRP_RUN_STATUSES, "draft"),
            ("notes", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "mrp_requirements",
        "mrp_requirement",
        (
            _CODE,
            ("run_id", "ref", "mrp_run", "run_code"),
            ("kind", "member", specs.REQUIREMENT_KINDS, None),
            ("item_code", "text"),
            ("required_qty", "int"),
            ("on_hand_qty", "int"),
            ("shortage_qty", "int"),
            ("suggested_qty", "int"),
            ("need_by_on", "opt_text"),
            _ACTOR,
        ),
    ),
)


CAPACITY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "capacity_resources",
        "capacity_resource",
        (
            _CODE,
            ("resource_kind", "member", specs.RESOURCE_KINDS, None),
            _ASSET_CODE0,
            ("hours_per_day", "int"),
            ("days_per_week", "int"),
            ("efficiency_bp", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "part_routings",
        "part_routing",
        (
            _CODE,
            _PART,
            ("resource_kind", "member", specs.RESOURCE_KINDS, None),
            ("minutes_per_casting", "int"),
            ("setup_minutes", "int0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "capacity_scenarios",
        "capacity_scenario",
        (
            _CODE,
            ("name", "text"),
            ("horizon_days", "int"),
            ("status", "member", specs.SCENARIO_STATUSES, "draft"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "capacity_demands",
        "capacity_demand",
        (
            _CODE,
            ("scenario_id", "ref", "capacity_scenario", "scenario_code"),
            _PART,
            ("quantity", "int"),
            ("due_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "capacity_evaluations",
        "capacity_evaluation",
        (
            _CODE,
            ("scenario_id", "ref", "capacity_scenario", "scenario_code"),
            ("resource_kind", "member", specs.RESOURCE_KINDS, None),
            ("required_minutes", "int"),
            ("available_minutes", "int"),
            ("utilisation_bp", "int"),
            ("evaluated_on", "text"),
            _ACTOR,
        ),
    ),
)


SCORECARD_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "customer_scorecards",
        "customer_scorecard",
        (
            _CODE,
            _CUSTOMER,
            ("period", "text"),
            ("status", "member", specs.SCORECARD_STATUSES, "draft"),
            ("published_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "scorecard_metrics",
        "scorecard_metric",
        (
            _CODE,
            ("scorecard_id", "ref", "customer_scorecard", "scorecard_code"),
            ("metric_kind", "member", specs.SCORECARD_METRICS, None),
            ("score_bp", "int"),
            ("weight_bp", "int"),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "scorecard_actions",
        "scorecard_action",
        (
            _CODE,
            ("scorecard_id", "ref", "customer_scorecard", "scorecard_code"),
            _DESCRIPTION,
            ("owner", "text0"),
            ("due_on", "opt_text"),
            ("status", "member", specs.SCORECARD_ACTION_STATUSES, "open"),
            ("evidence", "text0"),
            _ACTOR,
        ),
    ),
)


HEAT_TREATMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "ht_qualifications",
        "ht_qualification",
        (
            _CODE,
            ("asset_code", "text"),
            ("cycle_type", "member", specs.HT_CYCLE_TYPES, None),
            ("status", "member", specs.HT_QUAL_STATUSES, "qualified"),
            ("qualified_on", "text"),
            ("expires_on", "text"),
            ("setpoint_c", "int"),
            ("tolerance_c", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "ht_surveys",
        "ht_survey",
        (
            _CODE,
            ("qualification_id", "ref", "ht_qualification", "qualification_code"),
            ("survey_kind", "member", specs.HT_SURVEY_KINDS, None),
            _SURVEYED,
            ("setpoint_c", "int"),
            ("measured_min_c", "int"),
            ("measured_max_c", "int"),
            ("result", "text"),
            ("surveyor", "text0"),
            _ACTOR,
        ),
    ),
)
