"""Declarations: the closed vocabularies and transition tables every other
layer validates against. One home per piece of knowledge."""

from meltmark.errors import TransitionError, ValidationError
from meltmark.specs_growth import (
    COLLECTOR_COMPONENTS,
    COLLECTOR_CONDITIONS,
    COLLECTOR_VERDICTS,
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
    RESPIRATOR_KINDS,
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
    "CAMPAIGN_END_REASONS",
    "CAMPAIGN_STATUSES",
    "CARBON_SOURCES",
    "CHARACTERISTIC_CLASSES",
    "CHARACTERISTIC_STATUSES",
    "CLAIM_CATEGORIES",
    "CLAIM_STATUSES",
    "CLAUSE_KINDS",
    "COLLECTOR_COMPONENTS",
    "COLLECTOR_CONDITIONS",
    "COLLECTOR_VERDICTS",
    "CONTAINMENT_REASONS",
    "CONTAINMENT_STATUSES",
    "COQ_CATEGORIES",
    "COQ_CONFORMANCE",
    "COQ_ENTRY_STATUSES",
    "COQ_SUBCATEGORIES",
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
    "QUOTE_STATUSES",
    "QUOTE_TRANSITIONS",
    "RATE_CARD_STATUSES",
    "READINESS_AREAS",
    "READINESS_STATUSES",
    "REFRACTORY_KINDS",
    "REFRACTORY_STATUSES",
    "REFRACTORY_USE_KINDS",
    "REQUIREMENT_KINDS",
    "RESOURCE_KINDS",
    "RESPIRATOR_KINDS",
    "REVIEW_OUTCOMES",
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
    "WEAR_METALS",
    "WEAR_ZONES",
    "WELD_REPAIR_STATUSES",
]

ORDER_STATUSES = ("draft", "confirmed", "in_production", "completed", "cancelled")
# The order state machine. Terminal states map to the empty tuple.
ORDER_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("confirmed", "cancelled"),
    "confirmed": ("in_production", "cancelled"),
    "in_production": ("completed", "cancelled"),
    "completed": (),
    "cancelled": (),
}

HEAT_STATUSES = ("planned", "melted", "poured", "cancelled")
HEAT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "planned": ("melted", "cancelled"),
    "melted": ("poured", "cancelled"),
    "poured": (),
    "cancelled": (),
}

CHARGE_KINDS = ("ingot", "scrap", "returns", "alloying", "pig_iron", "other")

# Charge-material stock kinds. Ferroalloys are stocked under their trade
# name and charged as alloying additions; every other kind charges as itself.
MATERIAL_KINDS = ("ingot", "scrap", "returns", "ferroalloy", "pig_iron", "alloying", "other")
MATERIAL_CHARGE_KIND = {"ferroalloy": "alloying"}
CONSUMPTION_MODES = ("fifo", "specified")

# Physical assets that consume energy and receive maintenance. A treatment
# unit of kind oven/furnace is the "oven" of the shop floor.
ASSET_KINDS = ("furnace", "ladle", "treatment_unit")
ENERGY_SOURCES = ("heat", "cycle")

WORK_ORDER_KINDS = ("preventive", "breakdown", "reline", "inspection")
WORK_ORDER_STATUSES = ("open", "in_progress", "completed", "cancelled")
WORK_ORDER_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "open": ("in_progress", "cancelled"),
    "in_progress": ("completed", "cancelled"),
    "completed": (),
    "cancelled": (),
}

MOLD_STATUSES = ("prepared", "poured", "shakeout", "closed", "scrapped")
# A mold is poured once, shaken out once, then closed; scrapping is the
# escape hatch from any state before closing.
MOLD_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "prepared": ("poured", "scrapped"),
    "poured": ("shakeout", "scrapped"),
    "shakeout": ("closed", "scrapped"),
    "closed": (),
    "scrapped": (),
}

CORE_STATUSES = ("made", "installed", "scrapped")
BINDER_KINDS = ("resin", "sodium_silicate", "oil", "clay", "other")
# Core shop. Recipes state binder and moisture in basis points of sand
# mass; production records good and scrap cores separately so yield and
# defect rates are exact counts, never rounded percentages stored back.
CORE_MACHINE_KINDS = ("cold_box", "hot_box", "shell", "co2", "manual")
CORE_MACHINE_STATUSES = ("available", "maintenance", "retired")
CORE_RECIPE_STATUSES = ("active", "retired")
CORE_DEFECT_REASONS = (
    "broken",
    "soft",
    "gas",
    "dimension",
    "surface",
    "handling",
    "other",
)

LADLE_STATUSES = ("available", "in_use", "maintenance", "relining", "retired")
POUR_STATUSES = ("open", "completed", "cancelled")
# Pouring temperature must stay within this window of the alloy's stated
# pour temperature when the alloy declares one.
POUR_TEMP_TOLERANCE_C = 60

LOT_STATUSES = ("in_route", "completed", "scrapped")
# The default finishing route every casting lot follows, in order.
ROUTE_STEPS = ("shakeout", "cut_off", "grinding", "heat_treatment", "machining", "coating")
STEP_STATUSES = ("pending", "in_progress", "completed", "reworked")
# Shared scrap/rework/nonconformance reason vocabulary.
TREATMENT_UNIT_KINDS = ("furnace", "oven", "quench_tank")
TREATMENT_UNIT_STATUSES = ("available", "maintenance", "retired")
TREATMENT_KINDS = ("normalizing", "annealing", "quench", "temper", "stress_relief")
CYCLE_STATUSES = ("planned", "running", "completed", "cancelled")

# Inspection plan check kinds. Dimensional values are integer micrometres,
# hardness integer Brinell HB; ndt/visual checks are judged pass/fail with
# no numeric limits.
CHECK_KINDS = ("dimensional", "hardness", "ndt", "visual")
NUMERIC_CHECK_KINDS = ("dimensional", "hardness")
PLAN_STATUSES = ("active", "retired")
INSPECTION_STATUSES = ("open", "accepted", "rejected")
RESULT_VERDICTS = ("pass", "fail")
NCR_SEVERITIES = ("minor", "major", "critical")
NCR_STATUSES = ("open", "closed")
NCR_DISPOSITIONS = ("scrap", "rework", "use_as_is", "return_to_melt")

# Crew, shifts and labour. Rates are integer cents per minute; overtime
# past the daily threshold pays time-and-a-half, kept exact in milli-cents.
# Skills gate sign-off: pouring, heat treatment and inspection decisions
# name a certified employee, recorded as attribution, not authentication.
EMPLOYEE_ROLES = ("melter", "molder", "fettler", "inspector", "maintenance", "supervisor", "other")
EMPLOYEE_STATUSES = ("active", "inactive")
SKILLS = ("pouring", "heat_treatment", "inspection", "melting", "molding", "maintenance")
LABOUR_TARGETS = ("heat", "order", "work_order", "route_step")
OVERTIME_THRESHOLD_MINUTES = 480
MAX_BOOKING_MINUTES = 960

# Safety and permits. An expired permit linked to a furnace blocks
# melting on that furnace; permits not linked to an asset are tracked
# and reported but block nothing. Emissions values are milli-units of
# the stated unit so comparisons stay exact.
INCIDENT_KINDS = ("incident", "near_miss", "injury", "environmental")
INCIDENT_SEVERITIES = ("low", "medium", "high", "critical")
INCIDENT_STATUSES = ("open", "investigating", "closed")
PERMIT_KINDS = ("hot_work", "confined_space", "electrical", "environmental", "pressure", "other")
PERMIT_STATUSES = ("active", "suspended", "revoked")
EQUIPMENT_KINDS = ("ppe", "equipment", "lifting", "fire", "ventilation")
INSPECTION_RESULTS = ("pass", "fail")

# Customer returns (RMA), distinct from returns metal charged to heats.
# A return is authorised against a shipment, received, inspected line by
# line, then dispositioned: rework, scrap, credit, or restock.
RMA_STATUSES = ("authorised", "received", "inspected", "closed", "rejected")
RMA_DISPOSITIONS = ("pending", "rework", "scrap", "credit", "restock")

# Statistical process control. Values are integer milli-units of the
# series unit; mean, sigma and capability indices are exact Decimal.
SPC_KINDS = ("chemistry", "hardness", "dimensional", "temperature", "other")
SPC_STATUSES = ("active", "retired")
SPC_RULES = ("beyond_3sigma", "run_8", "trend_6", "two_of_three_2sigma")
# Cycle counts. Expected quantities snapshot at session creation;
# variances are investigated and adjustments approved by a second actor.
COUNT_KINDS = ("material", "tooling", "core", "finished", "all")
COUNT_SESSION_STATUSES = ("scheduled", "counting", "investigating", "closed")
COUNT_LINE_STATUSES = ("pending", "counted", "variance", "adjusted", "accepted")
COUNT_ITEM_KINDS = ("material_lot", "tooling", "core_part", "finished_stock")
# Cost roll-up. Standard costs are per good casting in cents by
# component; actuals are exact milli-cents allocated from heats, sand,
# lab readings, labour, energy and tooling amortisation.
STANDARD_COST_STATUSES = ("active", "retired")
COST_COMPONENTS = ("material", "sand", "lab", "labour", "energy", "tooling")

# Engineering change control. A part revision is draft until activated;
# activating one supersedes the previously active revision of that part.
# A superseded or obsolete revision blocks new orders naming it. Change
# requests are approved by a second person and implemented only when
# every recorded impact is closed.
REVISION_STATUSES = ("draft", "active", "superseded", "obsolete")
CHANGE_KINDS = ("request", "order")
CHANGE_STATUSES = ("draft", "submitted", "approved", "rejected", "implemented", "cancelled")
CHANGE_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("submitted", "cancelled"),
    "submitted": ("approved", "rejected", "cancelled"),
    "approved": ("implemented", "cancelled"),
    "rejected": (),
    "implemented": (),
    "cancelled": (),
}
IMPACT_AREAS = ("tooling", "pattern", "inventory", "orders", "inspection", "documents", "customer")
IMPACT_DISPOSITIONS = ("use_up", "rework", "scrap", "notify", "none")
IMPACT_STATUSES = ("open", "done")

# Finished-goods warehouse. Stock is counted in castings per bin;
# a bin's capacity is a hard ceiling for putaway and moves. Staging
# reserves quantity against a draft shipment without removing it;
# dispatch staging is what finally takes castings off the shelf.
BIN_STATUSES = ("active", "blocked", "retired")
STOCK_STATUSES = ("available", "quarantined", "depleted")
MOVEMENT_KINDS = ("putaway", "pick", "move", "stage", "dispatch", "adjust", "quarantine", "release")
STAGING_STATUSES = ("staged", "dispatched", "cancelled")
AGEING_BUCKETS = ((30, "0-30"), (60, "31-60"), (90, "61-90"), (None, "over-90"))

# Instrument calibration. Readings are integer milli-units of the
# instrument's unit; as-found error beyond tolerance quarantines the
# instrument and makes every heat/inspection since the last good
# calibration suspect until reviewed.
INSTRUMENT_KINDS = (
    "pyrometer",
    "scale",
    "spectrometer",
    "hardness_tester",
    "thermocouple",
    "other",
)
INSTRUMENT_STATUSES = ("active", "quarantined", "retired")
CALIBRATION_VERDICTS = ("pass", "adjusted", "fail")

# Supplier quality. The approved supplier list gates sending purchase
# orders once a supplier has approval records (adopted supplier by
# supplier, like the revision register). Corrective actions walk the
# 8D spine: containment, root cause, action, verification, closed.
AUDIT_RESULTS = ("pass", "conditional", "fail")
APPROVAL_STATUSES = ("approved", "conditional", "suspended", "removed")
APPROVAL_SCOPES = ("all", *MATERIAL_KINDS)
CORRECTIVE_STATUSES = ("open", "containment", "root_cause", "action", "verification", "closed")
CORRECTIVE_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "open": ("containment", "closed"),
    "containment": ("root_cause",),
    "root_cause": ("action",),
    "action": ("verification",),
    "verification": ("closed", "action"),
    "closed": (),
}

# Training and competency. A course certifies a skill for a validity
# window; competency requirements name the courses an operation needs.
# Expired or missing training blocks sign-off where a requirement
# exists. Actor remains attribution, not authentication.
COURSE_STATUSES = ("active", "retired")
TRAINING_RESULTS = ("pass", "fail")
OPERATIONS = (*ROUTE_STEPS, "melting", "pouring", "inspection", "maintenance", "molding")

# Document control. One approved revision of a document number is
# current; approving a new revision obsoletes the old, and obsolete
# revisions cannot be recorded as used. Work instructions link to
# route steps and parts so the floor can find the current revision.
DOCUMENT_KINDS = ("work_instruction", "procedure", "specification", "form", "policy")
DOCUMENT_STATUSES = ("draft", "approved", "obsolete")
DOCUMENT_LINK_KINDS = ("route_step", "part", "operation")
APPROVAL_DECISIONS = ("approved", "rejected")

# Waste and utilities. Waste mass is integer grams with disposal
# route and cost; utility quantities are integer milli-units of the
# stated unit over an explicit period, so intensity per tonne poured
# is exact arithmetic over recorded heats.
WASTE_STREAMS = ("slag", "dust", "sand_waste", "scrap_metal", "oil", "refractory", "other")
DISPOSAL_METHODS = ("landfill", "recycle", "contractor", "reuse", "treatment")
UTILITIES = ("water", "compressed_air", "electricity", "gas")

# Traceability and recall drills: a drill traces one lot, heat or
# material lot forward to customers and reconciles shipped, stocked
# and scrapped quantities against what was made.
RECALL_SCOPES = ("lot", "heat", "material_lot")
RECALL_STATUSES = ("open", "completed", "failed")

# Process FMEA and control plans. Severity, occurrence and detection
# are 1..10 scales; risk priority is their product and action priority
# follows the severity-first rule stated in fmea.py.
FMEA_STATUSES = ("draft", "approved", "superseded")
CONTROL_PLAN_STATUSES = ("draft", "approved", "superseded")
CONTROL_METHODS = ("measurement", "visual", "attribute", "spc", "record_review")
REACTION_PLANS = ("stop_and_contain", "sort_and_rework", "adjust_process", "escalate")

# Packaging and labelling: pack specifications per part/customer,
# packed units with label serials, and label verification scans.
PACKAGE_KINDS = ("crate", "pallet", "box", "stillage", "bag")
PACK_STATUSES = ("open", "sealed", "dispatched", "returned")
LABEL_RESULTS = ("match", "mismatch", "damaged", "missing")

# Internal audit programme: scheduled audits by area/process,
# findings graded major/minor/observation, and follow-up verification.
AUDIT_AREAS = (
    "melting",
    "molding",
    "finishing",
    "inspection",
    "warehouse",
    "purchasing",
    "engineering",
    "maintenance",
    "quality_system",
)
AUDIT_STATUSES = ("scheduled", "in_progress", "completed", "cancelled")
FINDING_GRADES = ("major", "minor", "observation", "positive")
FINDING_STATUSES = ("open", "action_agreed", "verified_closed")

# Measurement system analysis: gage studies with repeated readings by
# several operators on several parts; verdict from %GRR of tolerance.
MSA_STUDY_KINDS = ("gage_rr", "bias", "linearity", "attribute_agreement")
MSA_VERDICTS = ("acceptable", "conditional", "unacceptable")

# PPAP submissions: element checklist per part/customer, warrant
# disposition, and interim approval expiry.
PPAP_ELEMENTS = (
    "design_records",
    "engineering_change",
    "customer_approval",
    "dfmea",
    "process_flow",
    "pfmea",
    "control_plan",
    "msa",
    "dimensional_results",
    "material_results",
    "capability_studies",
    "qualified_lab",
    "appearance_approval",
    "sample_parts",
    "master_sample",
    "checking_aids",
    "customer_requirements",
    "part_submission_warrant",
)
PPAP_STATUSES = ("draft", "submitted", "approved", "interim", "rejected")
PPAP_LEVELS = (1, 2, 3, 4, 5)

# Customer complaints: intake, containment, root cause and corrective
# action tracked to customer-confirmed closure.
COMPLAINT_SOURCES = ("customer", "warranty", "field", "audit", "internal")
COMPLAINT_STATUSES = (
    "open",
    "containment",
    "root_cause",
    "corrective_action",
    "verification",
    "closed",
)
COMPLAINT_SEVERITIES = ("critical", "major", "minor")

# Layered process audits: short frequent checks by layer, each item
# judged conforming or not with immediate correction noted.
LPA_LAYERS = ("operator", "supervisor", "manager", "executive")
LPA_RESULTS = ("conforming", "nonconforming", "not_applicable")

REASON_CODES = (
    "porosity",
    "shrinkage",
    "crack",
    "misrun",
    "cold_shut",
    "sand_inclusion",
    "dimensional",
    "hardness",
    "surface",
    "handling_damage",
    "other",
)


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
