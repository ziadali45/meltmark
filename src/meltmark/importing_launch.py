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


_SUPPLIER_REF: Field = ("supplier_id", "ref", "supplier", "supplier_code")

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
            ("completed_on", "opt_text"),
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
            ("asset_code", "text0"),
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
            ("customer_id", "ref", "customer", "customer_code"),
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
            ("description", "text"),
            ("owner", "text0"),
            ("due_on", "opt_text"),
            ("status", "member", specs.SCORECARD_ACTION_STATUSES, "open"),
            ("evidence", "text0"),
            _ACTOR,
        ),
    ),
)


WARRANTY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "warranty_claims",
        "warranty_claim",
        (
            _CODE,
            ("customer_id", "ref", "customer", "customer_code"),
            _PART,
            ("failure_mode", "member", specs.FAILURE_MODES, None),
            ("quantity_claimed", "int"),
            ("quantity_confirmed", "int0"),
            ("claim_cost_cents", "int0"),
            ("status", "member", specs.WARRANTY_STATUSES, "open"),
            ("heat_code", "text0"),
            ("reported_on", "text"),
            ("closed_on", "opt_text"),
            ("resolution", "text0"),
            _ACTOR,
        ),
    ),
)


CONTAINMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "containment_plans",
        "containment_plan",
        (
            _CODE,
            ("customer_id", "ref", "customer", "customer_code"),
            _PART,
            ("reason", "member", specs.CONTAINMENT_REASONS, None),
            ("status", "member", specs.CONTAINMENT_STATUSES, "active"),
            ("started_on", "text"),
            ("review_on", "opt_text"),
            ("exit_quantity", "int"),
            ("exit_defect_bp", "int0"),
            ("exited_on", "opt_text"),
            ("extension_reason", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "containment_inspections",
        "containment_inspection",
        (
            _CODE,
            ("plan_id", "ref", "containment_plan", "plan_code"),
            ("inspected_on", "text"),
            ("quantity_inspected", "int"),
            ("defects_found", "int0"),
            ("escapes", "int0"),
            ("inspector", "text0"),
            _ACTOR,
        ),
    ),
)


OEE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "shift_records",
        "shift_record",
        (
            _CODE,
            ("asset_code", "text"),
            ("shift_on", "text"),
            ("planned_minutes", "int"),
            ("ideal_cycle_seconds", "int"),
            ("total_count", "int0"),
            ("good_count", "int0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "downtime_events",
        "downtime_event",
        (
            _CODE,
            ("asset_code", "text"),
            ("category", "member", specs.DOWNTIME_CATEGORIES, None),
            ("reason", "member", specs.DOWNTIME_REASONS, None),
            ("started_at", "text"),
            ("ended_at", "opt_text"),
            ("minutes", "int0"),
            ("note", "text0"),
            _ACTOR,
        ),
    ),
)


LPA_SCHEDULING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lpa_schedules",
        "lpa_schedule",
        (
            _CODE,
            ("layer", "member", specs.LPA_LAYERS, None),
            ("area", "member", specs.AUDIT_AREAS, None),
            ("frequency_days", "int"),
            ("auditor_role", "text0"),
            ("next_due_on", "text"),
            ("last_completed_on", "opt_text"),
            ("active", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "lpa_questions",
        "lpa_question",
        (
            _CODE,
            ("layer", "member", specs.LPA_LAYERS, None),
            ("area", "text0"),
            ("question", "text"),
            ("active", "int"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "lpa_completions",
        "lpa_completion",
        (
            _CODE,
            ("schedule_id", "ref", "lpa_schedule", "schedule_code"),
            ("check_code", "text0"),
            ("completed_on", "text"),
            ("due_on", "text"),
            ("on_time", "int"),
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
            ("surveyed_on", "text"),
            ("setpoint_c", "int"),
            ("measured_min_c", "int"),
            ("measured_max_c", "int"),
            ("result", "text"),
            ("surveyor", "text0"),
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
