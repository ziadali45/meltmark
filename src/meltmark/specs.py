"""Declarations: the closed vocabularies and transition tables every other
layer validates against. One home per piece of knowledge."""

from meltmark.errors import TransitionError, ValidationError
from meltmark.specs_core import AGEING_BUCKETS as AGEING_BUCKETS
from meltmark.specs_core import APPROVAL_DECISIONS as APPROVAL_DECISIONS
from meltmark.specs_core import APPROVAL_SCOPES as APPROVAL_SCOPES
from meltmark.specs_core import APPROVAL_STATUSES as APPROVAL_STATUSES
from meltmark.specs_core import ASSET_KINDS as ASSET_KINDS
from meltmark.specs_core import AUDIT_AREAS as AUDIT_AREAS
from meltmark.specs_core import AUDIT_RESULTS as AUDIT_RESULTS
from meltmark.specs_core import AUDIT_STATUSES as AUDIT_STATUSES
from meltmark.specs_core import BIN_STATUSES as BIN_STATUSES
from meltmark.specs_core import BINDER_KINDS as BINDER_KINDS
from meltmark.specs_core import CALIBRATION_VERDICTS as CALIBRATION_VERDICTS
from meltmark.specs_core import CHANGE_KINDS as CHANGE_KINDS
from meltmark.specs_core import CHANGE_STATUSES as CHANGE_STATUSES
from meltmark.specs_core import CHANGE_TRANSITIONS as CHANGE_TRANSITIONS
from meltmark.specs_core import CHARGE_KINDS as CHARGE_KINDS
from meltmark.specs_core import CHECK_KINDS as CHECK_KINDS
from meltmark.specs_core import COMPLAINT_SEVERITIES as COMPLAINT_SEVERITIES
from meltmark.specs_core import COMPLAINT_SOURCES as COMPLAINT_SOURCES
from meltmark.specs_core import COMPLAINT_STATUSES as COMPLAINT_STATUSES
from meltmark.specs_core import CONSUMPTION_MODES as CONSUMPTION_MODES
from meltmark.specs_core import CONTROL_METHODS as CONTROL_METHODS
from meltmark.specs_core import CONTROL_PLAN_STATUSES as CONTROL_PLAN_STATUSES
from meltmark.specs_core import CORE_DEFECT_REASONS as CORE_DEFECT_REASONS
from meltmark.specs_core import CORE_MACHINE_KINDS as CORE_MACHINE_KINDS
from meltmark.specs_core import CORE_MACHINE_STATUSES as CORE_MACHINE_STATUSES
from meltmark.specs_core import CORE_RECIPE_STATUSES as CORE_RECIPE_STATUSES
from meltmark.specs_core import CORE_STATUSES as CORE_STATUSES
from meltmark.specs_core import CORRECTIVE_STATUSES as CORRECTIVE_STATUSES
from meltmark.specs_core import CORRECTIVE_TRANSITIONS as CORRECTIVE_TRANSITIONS
from meltmark.specs_core import COST_COMPONENTS as COST_COMPONENTS
from meltmark.specs_core import COUNT_ITEM_KINDS as COUNT_ITEM_KINDS
from meltmark.specs_core import COUNT_KINDS as COUNT_KINDS
from meltmark.specs_core import COUNT_LINE_STATUSES as COUNT_LINE_STATUSES
from meltmark.specs_core import COUNT_SESSION_STATUSES as COUNT_SESSION_STATUSES
from meltmark.specs_core import COURSE_STATUSES as COURSE_STATUSES
from meltmark.specs_core import CYCLE_STATUSES as CYCLE_STATUSES
from meltmark.specs_core import DISPOSAL_METHODS as DISPOSAL_METHODS
from meltmark.specs_core import DOCUMENT_KINDS as DOCUMENT_KINDS
from meltmark.specs_core import DOCUMENT_LINK_KINDS as DOCUMENT_LINK_KINDS
from meltmark.specs_core import DOCUMENT_STATUSES as DOCUMENT_STATUSES
from meltmark.specs_core import EMPLOYEE_ROLES as EMPLOYEE_ROLES
from meltmark.specs_core import EMPLOYEE_STATUSES as EMPLOYEE_STATUSES
from meltmark.specs_core import ENERGY_SOURCES as ENERGY_SOURCES
from meltmark.specs_core import EQUIPMENT_KINDS as EQUIPMENT_KINDS
from meltmark.specs_core import FINDING_GRADES as FINDING_GRADES
from meltmark.specs_core import FINDING_STATUSES as FINDING_STATUSES
from meltmark.specs_core import FMEA_STATUSES as FMEA_STATUSES
from meltmark.specs_core import HEAT_STATUSES as HEAT_STATUSES
from meltmark.specs_core import HEAT_TRANSITIONS as HEAT_TRANSITIONS
from meltmark.specs_core import IMPACT_AREAS as IMPACT_AREAS
from meltmark.specs_core import IMPACT_DISPOSITIONS as IMPACT_DISPOSITIONS
from meltmark.specs_core import IMPACT_STATUSES as IMPACT_STATUSES
from meltmark.specs_core import INCIDENT_KINDS as INCIDENT_KINDS
from meltmark.specs_core import INCIDENT_SEVERITIES as INCIDENT_SEVERITIES
from meltmark.specs_core import INCIDENT_STATUSES as INCIDENT_STATUSES
from meltmark.specs_core import INSPECTION_RESULTS as INSPECTION_RESULTS
from meltmark.specs_core import INSPECTION_STATUSES as INSPECTION_STATUSES
from meltmark.specs_core import INSTRUMENT_KINDS as INSTRUMENT_KINDS
from meltmark.specs_core import INSTRUMENT_STATUSES as INSTRUMENT_STATUSES
from meltmark.specs_core import LABEL_RESULTS as LABEL_RESULTS
from meltmark.specs_core import LABOUR_TARGETS as LABOUR_TARGETS
from meltmark.specs_core import LADLE_STATUSES as LADLE_STATUSES
from meltmark.specs_core import LOT_STATUSES as LOT_STATUSES
from meltmark.specs_core import LPA_LAYERS as LPA_LAYERS
from meltmark.specs_core import LPA_RESULTS as LPA_RESULTS
from meltmark.specs_core import MATERIAL_CHARGE_KIND as MATERIAL_CHARGE_KIND
from meltmark.specs_core import MATERIAL_KINDS as MATERIAL_KINDS
from meltmark.specs_core import MAX_BOOKING_MINUTES as MAX_BOOKING_MINUTES
from meltmark.specs_core import MOLD_STATUSES as MOLD_STATUSES
from meltmark.specs_core import MOLD_TRANSITIONS as MOLD_TRANSITIONS
from meltmark.specs_core import MOVEMENT_KINDS as MOVEMENT_KINDS
from meltmark.specs_core import MSA_STUDY_KINDS as MSA_STUDY_KINDS
from meltmark.specs_core import MSA_VERDICTS as MSA_VERDICTS
from meltmark.specs_core import NCR_DISPOSITIONS as NCR_DISPOSITIONS
from meltmark.specs_core import NCR_SEVERITIES as NCR_SEVERITIES
from meltmark.specs_core import NCR_STATUSES as NCR_STATUSES
from meltmark.specs_core import NUMERIC_CHECK_KINDS as NUMERIC_CHECK_KINDS
from meltmark.specs_core import OPERATIONS as OPERATIONS
from meltmark.specs_core import ORDER_STATUSES as ORDER_STATUSES
from meltmark.specs_core import ORDER_TRANSITIONS as ORDER_TRANSITIONS
from meltmark.specs_core import OVERTIME_THRESHOLD_MINUTES as OVERTIME_THRESHOLD_MINUTES
from meltmark.specs_core import PACK_STATUSES as PACK_STATUSES
from meltmark.specs_core import PACKAGE_KINDS as PACKAGE_KINDS
from meltmark.specs_core import PERMIT_KINDS as PERMIT_KINDS
from meltmark.specs_core import PERMIT_STATUSES as PERMIT_STATUSES
from meltmark.specs_core import PLAN_STATUSES as PLAN_STATUSES
from meltmark.specs_core import POUR_STATUSES as POUR_STATUSES
from meltmark.specs_core import POUR_TEMP_TOLERANCE_C as POUR_TEMP_TOLERANCE_C
from meltmark.specs_core import PPAP_ELEMENTS as PPAP_ELEMENTS
from meltmark.specs_core import PPAP_LEVELS as PPAP_LEVELS
from meltmark.specs_core import PPAP_STATUSES as PPAP_STATUSES
from meltmark.specs_core import REACTION_PLANS as REACTION_PLANS
from meltmark.specs_core import REASON_CODES as REASON_CODES
from meltmark.specs_core import RECALL_SCOPES as RECALL_SCOPES
from meltmark.specs_core import RECALL_STATUSES as RECALL_STATUSES
from meltmark.specs_core import RESULT_VERDICTS as RESULT_VERDICTS
from meltmark.specs_core import REVISION_STATUSES as REVISION_STATUSES
from meltmark.specs_core import RMA_DISPOSITIONS as RMA_DISPOSITIONS
from meltmark.specs_core import RMA_STATUSES as RMA_STATUSES
from meltmark.specs_core import ROUTE_STEPS as ROUTE_STEPS
from meltmark.specs_core import SKILLS as SKILLS
from meltmark.specs_core import SPC_KINDS as SPC_KINDS
from meltmark.specs_core import SPC_RULES as SPC_RULES
from meltmark.specs_core import SPC_STATUSES as SPC_STATUSES
from meltmark.specs_core import STAGING_STATUSES as STAGING_STATUSES
from meltmark.specs_core import STANDARD_COST_STATUSES as STANDARD_COST_STATUSES
from meltmark.specs_core import STEP_STATUSES as STEP_STATUSES
from meltmark.specs_core import STOCK_STATUSES as STOCK_STATUSES
from meltmark.specs_core import TRAINING_RESULTS as TRAINING_RESULTS
from meltmark.specs_core import TREATMENT_KINDS as TREATMENT_KINDS
from meltmark.specs_core import TREATMENT_UNIT_KINDS as TREATMENT_UNIT_KINDS
from meltmark.specs_core import TREATMENT_UNIT_STATUSES as TREATMENT_UNIT_STATUSES
from meltmark.specs_core import UTILITIES as UTILITIES
from meltmark.specs_core import WASTE_STREAMS as WASTE_STREAMS
from meltmark.specs_core import WORK_ORDER_KINDS as WORK_ORDER_KINDS
from meltmark.specs_core import WORK_ORDER_STATUSES as WORK_ORDER_STATUSES
from meltmark.specs_core import WORK_ORDER_TRANSITIONS as WORK_ORDER_TRANSITIONS
from meltmark.specs_growth import (
    BLAST_MACHINE_KINDS,
    BLAST_MACHINE_STATUSES,
    BURNER_KINDS,
    BURNER_STATUSES,
    CHARGE_PLAN_STATUSES,
    CLEANLINESS_GRADES,
    COATING_KINDS,
    COATING_LINE_STATUSES,
    COATING_VERDICTS,
    COIL_STATUSES,
    COIL_VERDICTS,
    COLLECTOR_COMPONENTS,
    COLLECTOR_CONDITIONS,
    COLLECTOR_VERDICTS,
    COMPRESSOR_KINDS,
    COMPRESSOR_STATUSES,
    COOLING_SYSTEM_KINDS,
    COOLING_SYSTEM_STATUSES,
    CORE_BATCH_STATUSES,
    CORE_STORAGE_VERDICTS,
    CORE_STORE_STATUSES,
    CUP_KINDS,
    CURVE_SAMPLE_STATUSES,
    CURVE_VERDICTS,
    DECLARATION_STATUSES,
    DUST_STATUSES,
    ETCHANTS,
    FIT_EXERCISES,
    FIT_METHODS,
    FIT_STATUSES,
    FIT_VERDICTS,
    FIVE_S_PILLARS,
    FIVE_S_STATUSES,
    FLUE_VERDICTS,
    FORKLIFT_COMPONENTS,
    FORKLIFT_CONDITIONS,
    FORKLIFT_STATUSES,
    FORKLIFT_VERDICTS,
    GATING_DESIGN_STATUSES,
    GATING_SYSTEMS,
    GATING_TRIAL_VERDICTS,
    GRAPHITE_FORMS,
    HEAT_STRESS_STATUSES,
    HEAT_STRESS_VERDICTS,
    HOT_WORK_CHECK_RESULTS,
    HOT_WORK_CHECKS,
    HOT_WORK_KINDS,
    HOT_WORK_STATUSES,
    INDICATION_DISPOSITIONS,
    INDICATION_KINDS,
    KAIZEN_CATEGORIES,
    KAIZEN_STATUSES,
    LEAK_SEVERITIES,
    LEAK_STATUSES,
    LIFTING_KINDS,
    LIFTING_RESULTS,
    LIFTING_STATUSES,
    LOTO_AUDIT_RESULTS,
    LOTO_ENERGY_KINDS,
    LOTO_STATUSES,
    MEASUREMENT_AXES,
    MECH_BATCH_STATUSES,
    MECH_RESULTS,
    MECH_TEST_KINDS,
    MEDIA_KINDS,
    METABOLIC_CATEGORIES,
    MICRO_SAMPLE_STATUSES,
    MICRO_VERDICTS,
    NDT_METHODS,
    NDT_RESULTS,
    NDT_STATUSES,
    NOISE_STATUSES,
    NOISE_TASKS,
    NOISE_VERDICTS,
    OIL_SAMPLE_STATUSES,
    OIL_VERDICTS,
    QUENCH_MEDIA,
    QUENCH_TANK_STATUSES,
    QUENCH_VERDICTS,
    RECLAIM_VERDICTS,
    RECLAIMER_KINDS,
    RECLAIMER_STATUSES,
    RESPIRATOR_KINDS,
    SAFETY_TEST_KINDS,
    SAFETY_TEST_RESULTS,
    SEQUENCE_STATUSES,
    SEQUENCE_STEP_STATUSES,
    SILICA_STATUSES,
    SILICA_TASKS,
    SILICA_VERDICTS,
    SPECIMEN_SOURCES,
    SPECIMEN_VERDICTS,
    SUBSTANCE_CATEGORIES,
    SURVEY_STATUSES,
    VIBRATION_ZONES,
    WATER_TEST_VERDICTS,
    WATER_TREATMENT_KINDS,
    WEAR_METALS,
)
from meltmark.specs_launch import (
    AGREEMENT_STATUSES,
    AGREEMENT_TRANSITIONS,
    ALLOCATION_MODES,
    ALLOY_FAMILIES,
    ALLOY_STATUSES,
    APQP_PHASES,
    APQP_STATUSES,
    APQP_TRANSITIONS,
    CAMPAIGN_END_REASONS,
    CAMPAIGN_STATUSES,
    CARBON_SOURCES,
    CHARACTERISTIC_CLASSES,
    CHARACTERISTIC_STATUSES,
    CLAIM_CATEGORIES,
    CLAIM_STATUSES,
    CLAUSE_KINDS,
    CONTAINMENT_REASONS,
    CONTAINMENT_STATUSES,
    COQ_CATEGORIES,
    COQ_CONFORMANCE,
    COQ_ENTRY_STATUSES,
    COQ_SUBCATEGORIES,
    CREDIT_NOTE_STATUSES,
    CRITERION_KINDS,
    CSR_CATEGORIES,
    CSR_STATUSES,
    DELIVERABLE_STATUSES,
    DEVELOPMENT_PLAN_STATUSES,
    DEVIATION_STATUSES,
    DISCIPLINE_STATUSES,
    DISTRIBUTION_DIVISOR_SQUARED,
    DOWNTIME_CATEGORIES,
    DOWNTIME_REASONS,
    EIGHT_D_DISCIPLINES,
    EIGHT_D_STATUSES,
    ELEMENTS,
    ENERGY_ACTION_STATUSES,
    ENERGY_BUDGET_WARN_BP,
    ENERGY_REVIEW_STATUSES,
    FAI_DISPOSITIONS,
    FAI_REASONS,
    FAILURE_MODES,
    FURNACE_KINDS,
    FURNACE_STATUSES,
    GATE_DECISIONS,
    HANDOVER_AREAS,
    HANDOVER_ITEM_STATUSES,
    HANDOVER_SEVERITIES,
    HANDOVER_STATUSES,
    HEAT_DECISIONS,
    HT_CYCLE_TYPES,
    HT_QUAL_STATUSES,
    HT_SURVEY_KINDS,
    IMPROVEMENT_STATUSES,
    INVOICE_STATUSES,
    LINE_STATUSES,
    LINING_ASSET_KINDS,
    LINING_CAMPAIGN_STATUSES,
    LINING_END_REASONS,
    LINING_LOCATIONS,
    LINING_MATERIALS,
    LPA_GRACE_DAYS,
    MAX_CORRECTION_BP,
    MEASURABLE_CLAUSES,
    MELT_TREATMENT_KINDS,
    MRP_RUN_STATUSES,
    PATCH_KINDS,
    PAYMENT_METHODS,
    PHASE_OUT_REASONS,
    PHASE_OUT_STATUSES,
    POWER_READING_KINDS,
    PURCHASE_ORDER_STATUSES,
    PURCHASE_ORDER_TRANSITIONS,
    QUOTE_STATUSES,
    QUOTE_TRANSITIONS,
    RATE_CARD_STATUSES,
    READINESS_AREAS,
    READINESS_STATUSES,
    REFRACTORY_KINDS,
    REFRACTORY_STATUSES,
    REFRACTORY_USE_KINDS,
    REQUIREMENT_KINDS,
    RESOURCE_KINDS,
    REVIEW_OUTCOMES,
    SAMPLE_KINDS,
    SAND_BATCH_STATUSES,
    SAND_EVENT_KINDS,
    SAND_KINDS,
    SAND_VERDICTS,
    SCENARIO_STATUSES,
    SCHEDULE_KINDS,
    SCHEDULE_STATUSES,
    SCORECARD_ACTION_STATUSES,
    SCORECARD_METRICS,
    SCORECARD_STATUSES,
    SHIPMENT_STATUSES,
    SHIPMENT_TRANSITIONS,
    STATION_KINDS,
    SUPPLIER_PPAP_SCOPES,
    SUPPLIER_PPAP_STATUSES,
    SUPPLIER_STATUSES,
    SWITCHING_SEVERITIES,
    TOOLING_INSPECTION_KINDS,
    TOOLING_INSPECTION_RESULTS,
    TOOLING_KINDS,
    TOOLING_MATERIALS,
    TOOLING_REPAIR_STATUSES,
    TOOLING_RETIREMENT_REASONS,
    TOOLING_STATUSES,
    TRIAL_STATUSES,
    TUR_ADEQUATE_BP,
    UNCERTAINTY_DISTRIBUTIONS,
    UNCERTAINTY_SOURCES,
    VALIDATION_KINDS,
    VALIDATION_RUN_RESULTS,
    VALIDATION_STATUSES,
    VISIT_OUTCOMES,
    VISIT_PURPOSES,
    WARRANTY_STATUSES,
    WEAR_ZONES,
    WELD_REPAIR_STATUSES,
)

__all__ = [
    "AGREEMENT_STATUSES",
    "AGREEMENT_TRANSITIONS",
    "ALLOCATION_MODES",
    "ALLOY_FAMILIES",
    "ALLOY_STATUSES",
    "APQP_PHASES",
    "APQP_STATUSES",
    "APQP_TRANSITIONS",
    "BLAST_MACHINE_KINDS",
    "BLAST_MACHINE_STATUSES",
    "BURNER_KINDS",
    "BURNER_STATUSES",
    "CAMPAIGN_END_REASONS",
    "CAMPAIGN_STATUSES",
    "CARBON_SOURCES",
    "CHARACTERISTIC_CLASSES",
    "CHARACTERISTIC_STATUSES",
    "CHARGE_PLAN_STATUSES",
    "CLAIM_CATEGORIES",
    "CLAIM_STATUSES",
    "CLAUSE_KINDS",
    "CLEANLINESS_GRADES",
    "COATING_KINDS",
    "COATING_LINE_STATUSES",
    "COATING_VERDICTS",
    "COIL_STATUSES",
    "COIL_VERDICTS",
    "COLLECTOR_COMPONENTS",
    "COLLECTOR_CONDITIONS",
    "COLLECTOR_VERDICTS",
    "COMPRESSOR_KINDS",
    "COMPRESSOR_STATUSES",
    "CONTAINMENT_REASONS",
    "CONTAINMENT_STATUSES",
    "COOLING_SYSTEM_KINDS",
    "COOLING_SYSTEM_STATUSES",
    "COQ_CATEGORIES",
    "COQ_CONFORMANCE",
    "COQ_ENTRY_STATUSES",
    "COQ_SUBCATEGORIES",
    "CORE_BATCH_STATUSES",
    "CORE_STORAGE_VERDICTS",
    "CORE_STORE_STATUSES",
    "CREDIT_NOTE_STATUSES",
    "CRITERION_KINDS",
    "CSR_CATEGORIES",
    "CSR_STATUSES",
    "CUP_KINDS",
    "CURVE_SAMPLE_STATUSES",
    "CURVE_VERDICTS",
    "DECLARATION_STATUSES",
    "DELIVERABLE_STATUSES",
    "DEVELOPMENT_PLAN_STATUSES",
    "DEVIATION_STATUSES",
    "DISCIPLINE_STATUSES",
    "DISTRIBUTION_DIVISOR_SQUARED",
    "DOWNTIME_CATEGORIES",
    "DOWNTIME_REASONS",
    "DUST_STATUSES",
    "EIGHT_D_DISCIPLINES",
    "EIGHT_D_STATUSES",
    "ELEMENTS",
    "ENERGY_ACTION_STATUSES",
    "ENERGY_BUDGET_WARN_BP",
    "ENERGY_REVIEW_STATUSES",
    "ETCHANTS",
    "FAILURE_MODES",
    "FAI_DISPOSITIONS",
    "FAI_REASONS",
    "FIT_EXERCISES",
    "FIT_METHODS",
    "FIT_STATUSES",
    "FIT_VERDICTS",
    "FIVE_S_PILLARS",
    "FIVE_S_STATUSES",
    "FLUE_VERDICTS",
    "FORKLIFT_COMPONENTS",
    "FORKLIFT_CONDITIONS",
    "FORKLIFT_STATUSES",
    "FORKLIFT_VERDICTS",
    "FURNACE_KINDS",
    "FURNACE_STATUSES",
    "GATE_DECISIONS",
    "GATING_DESIGN_STATUSES",
    "GATING_SYSTEMS",
    "GATING_TRIAL_VERDICTS",
    "GRAPHITE_FORMS",
    "HANDOVER_AREAS",
    "HANDOVER_ITEM_STATUSES",
    "HANDOVER_SEVERITIES",
    "HANDOVER_STATUSES",
    "HEAT_DECISIONS",
    "HEAT_STRESS_STATUSES",
    "HEAT_STRESS_VERDICTS",
    "HOT_WORK_CHECKS",
    "HOT_WORK_CHECK_RESULTS",
    "HOT_WORK_KINDS",
    "HOT_WORK_STATUSES",
    "HT_CYCLE_TYPES",
    "HT_QUAL_STATUSES",
    "HT_SURVEY_KINDS",
    "IMPROVEMENT_STATUSES",
    "INDICATION_DISPOSITIONS",
    "INDICATION_KINDS",
    "INVOICE_STATUSES",
    "KAIZEN_CATEGORIES",
    "KAIZEN_STATUSES",
    "LEAK_SEVERITIES",
    "LEAK_STATUSES",
    "LIFTING_KINDS",
    "LIFTING_RESULTS",
    "LIFTING_STATUSES",
    "LINE_STATUSES",
    "LINING_ASSET_KINDS",
    "LINING_CAMPAIGN_STATUSES",
    "LINING_END_REASONS",
    "LINING_LOCATIONS",
    "LINING_MATERIALS",
    "LOTO_AUDIT_RESULTS",
    "LOTO_ENERGY_KINDS",
    "LOTO_STATUSES",
    "LPA_GRACE_DAYS",
    "MAX_CORRECTION_BP",
    "MEASURABLE_CLAUSES",
    "MEASUREMENT_AXES",
    "MECH_BATCH_STATUSES",
    "MECH_RESULTS",
    "MECH_TEST_KINDS",
    "MEDIA_KINDS",
    "MELT_TREATMENT_KINDS",
    "METABOLIC_CATEGORIES",
    "MICRO_SAMPLE_STATUSES",
    "MICRO_VERDICTS",
    "MRP_RUN_STATUSES",
    "NDT_METHODS",
    "NDT_RESULTS",
    "NDT_STATUSES",
    "NOISE_STATUSES",
    "NOISE_TASKS",
    "NOISE_VERDICTS",
    "OIL_SAMPLE_STATUSES",
    "OIL_VERDICTS",
    "PATCH_KINDS",
    "PAYMENT_METHODS",
    "PHASE_OUT_REASONS",
    "PHASE_OUT_STATUSES",
    "POWER_READING_KINDS",
    "PURCHASE_ORDER_STATUSES",
    "PURCHASE_ORDER_TRANSITIONS",
    "QUENCH_MEDIA",
    "QUENCH_TANK_STATUSES",
    "QUENCH_VERDICTS",
    "QUOTE_STATUSES",
    "QUOTE_TRANSITIONS",
    "RATE_CARD_STATUSES",
    "READINESS_AREAS",
    "READINESS_STATUSES",
    "RECLAIMER_KINDS",
    "RECLAIMER_STATUSES",
    "RECLAIM_VERDICTS",
    "REFRACTORY_KINDS",
    "REFRACTORY_STATUSES",
    "REFRACTORY_USE_KINDS",
    "REQUIREMENT_KINDS",
    "RESOURCE_KINDS",
    "RESPIRATOR_KINDS",
    "REVIEW_OUTCOMES",
    "SAFETY_TEST_KINDS",
    "SAFETY_TEST_RESULTS",
    "SAMPLE_KINDS",
    "SAND_BATCH_STATUSES",
    "SAND_EVENT_KINDS",
    "SAND_KINDS",
    "SAND_VERDICTS",
    "SCENARIO_STATUSES",
    "SCHEDULE_KINDS",
    "SCHEDULE_STATUSES",
    "SCORECARD_ACTION_STATUSES",
    "SCORECARD_METRICS",
    "SCORECARD_STATUSES",
    "SEQUENCE_STATUSES",
    "SEQUENCE_STEP_STATUSES",
    "SHIPMENT_STATUSES",
    "SHIPMENT_TRANSITIONS",
    "SILICA_STATUSES",
    "SILICA_TASKS",
    "SILICA_VERDICTS",
    "SPECIMEN_SOURCES",
    "SPECIMEN_VERDICTS",
    "STATION_KINDS",
    "SUBSTANCE_CATEGORIES",
    "SUPPLIER_PPAP_SCOPES",
    "SUPPLIER_PPAP_STATUSES",
    "SUPPLIER_STATUSES",
    "SURVEY_STATUSES",
    "SWITCHING_SEVERITIES",
    "TOOLING_INSPECTION_KINDS",
    "TOOLING_INSPECTION_RESULTS",
    "TOOLING_KINDS",
    "TOOLING_MATERIALS",
    "TOOLING_REPAIR_STATUSES",
    "TOOLING_RETIREMENT_REASONS",
    "TOOLING_STATUSES",
    "TRIAL_STATUSES",
    "TUR_ADEQUATE_BP",
    "UNCERTAINTY_DISTRIBUTIONS",
    "UNCERTAINTY_SOURCES",
    "VALIDATION_KINDS",
    "VALIDATION_RUN_RESULTS",
    "VALIDATION_STATUSES",
    "VIBRATION_ZONES",
    "VISIT_OUTCOMES",
    "VISIT_PURPOSES",
    "WARRANTY_STATUSES",
    "WATER_TEST_VERDICTS",
    "WATER_TREATMENT_KINDS",
    "WEAR_METALS",
    "WEAR_ZONES",
    "WELD_REPAIR_STATUSES",
]


def check_member(value: str, allowed: tuple[str, ...], what: str) -> str:
    """Canonical vocabulary member for a value, matched without case
    sensitivity so uppercase vocabularies (zones A-D) and lowercase
    ones share one validation path."""
    cleaned = value.strip().lower()
    for candidate in allowed:
        if candidate.lower() == cleaned:
            return candidate
    raise ValidationError(f"{what} must be one of {', '.join(allowed)}; got {value!r}")


def member_filter(
    clause: str, value: str | None, allowed: tuple[str, ...], what: str
) -> tuple[str, str | None]:
    """One optional list filter on a vocabulary column: validated when
    given, skipped by Store.filtered when None."""
    return clause, check_member(value, allowed, what) if value else None


def check_transition(
    entity: str, code: str, current: str, target: str, transitions: dict[str, tuple[str, ...]]
) -> None:
    """Raise TransitionError unless current -> target is in the table.
    One message shape for every state machine in the system."""
    allowed = transitions[current]
    if target not in allowed:
        raise TransitionError(
            f"{entity} {code} cannot go {current} -> {target}; "
            f"allowed: {', '.join(allowed) or 'none (terminal)'}"
        )


def check_element(value: str) -> str:
    cleaned = value.strip()
    # Normalise case: "SI" -> "Si", "c" -> "C".
    normalised = cleaned[:1].upper() + cleaned[1:].lower() if cleaned else ""
    if normalised not in ELEMENTS:
        raise ValidationError(f"unknown element {value!r}; known: {', '.join(ELEMENTS)}")
    return normalised
