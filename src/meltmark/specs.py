"""Declarations: the closed vocabularies and transition tables every other
layer validates against. One home per piece of knowledge."""

from meltmark.errors import TransitionError, ValidationError

ALLOY_FAMILIES = ("iron", "steel", "aluminium", "copper", "zinc", "magnesium", "nickel", "other")
ALLOY_STATUSES = ("active", "retired")

# Element symbols that may appear in a chemistry specification. A closed list
# keeps typos ("SI" vs "Si") from becoming two different elements.
ELEMENTS = (
    "C",
    "Si",
    "Mn",
    "P",
    "S",
    "Cr",
    "Ni",
    "Mo",
    "Cu",
    "Al",
    "Mg",
    "Zn",
    "Ti",
    "V",
    "Nb",
    "W",
    "Co",
    "Sn",
    "Pb",
    "Fe",
    "B",
    "N",
    "Ca",
    "Ce",
)

TOOLING_KINDS = ("pattern", "core_box")
TOOLING_STATUSES = ("available", "maintenance", "retired")
TOOLING_MATERIALS = ("wood", "aluminium", "steel", "resin", "other")
# Pattern-shop lifecycle. A conditional inspection keeps the tool in
# service with a repair expected; a failed one puts it in maintenance.
TOOLING_INSPECTION_KINDS = ("visual", "dimensional", "trial_casting", "storage_audit")
TOOLING_INSPECTION_RESULTS = ("pass", "conditional", "fail")
TOOLING_REPAIR_STATUSES = ("open", "completed", "cancelled")
TOOLING_RETIREMENT_REASONS = ("worn_out", "damaged", "superseded", "part_discontinued", "other")

FURNACE_KINDS = ("induction", "cupola", "arc", "crucible", "reverberatory")
FURNACE_STATUSES = ("available", "maintenance", "relining", "retired")
# Furnace campaigns and refractory. Lining thickness is integer tenths
# of a millimetre; a campaign ends on heats, thickness, age, damage or
# a planned reline, whichever the shop records first.
REFRACTORY_KINDS = ("brick", "castable", "ramming", "mortar", "insulation", "other")
REFRACTORY_STATUSES = ("active", "retired")
CAMPAIGN_STATUSES = ("active", "ended")
CAMPAIGN_END_REASONS = ("heat_limit", "lining_thin", "age", "damage", "planned_reline", "other")
REFRACTORY_USE_KINDS = ("reline", "patch", "repair", "top_up")
LINING_LOCATIONS = ("sidewall", "bottom", "slag_line", "roof", "spout", "other")
POWER_READING_KINDS = ("coil", "power_supply", "busbar", "cooling")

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

# Commercial vocabularies. Quotations move draft -> sent -> a decision;
# expiry is a decision the calendar makes, recorded like any other.
RATE_CARD_STATUSES = ("active", "retired")
QUOTE_STATUSES = ("draft", "sent", "accepted", "rejected", "expired", "cancelled")
QUOTE_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("sent", "cancelled"),
    "sent": ("accepted", "rejected", "expired", "cancelled"),
    "accepted": (),
    "rejected": (),
    "expired": (),
    "cancelled": (),
}

SUPPLIER_STATUSES = ("active", "inactive")
PURCHASE_ORDER_STATUSES = ("draft", "sent", "partially_received", "received", "cancelled")
# Receipts drive partially_received/received; the manual transitions are
# sending a draft and cancelling before anything has arrived.
PURCHASE_ORDER_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("sent", "cancelled"),
    "sent": ("partially_received", "received", "cancelled"),
    "partially_received": ("received",),
    "received": (),
    "cancelled": (),
}

SHIPMENT_STATUSES = ("draft", "dispatched", "delivered", "cancelled")
SHIPMENT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("dispatched", "cancelled"),
    "dispatched": ("delivered",),
    "delivered": (),
    "cancelled": (),
}

INVOICE_STATUSES = ("draft", "issued", "partially_paid", "paid", "void")
CREDIT_NOTE_STATUSES = ("issued", "applied", "void")
PAYMENT_METHODS = ("bank_transfer", "card", "cash", "cheque", "other")
ALLOCATION_MODES = ("oldest", "proportional")

# Calendar entries book one asset for one window. A maintenance entry is a
# window that blocks production bookings on that asset, not work itself.
SCHEDULE_KINDS = ("heat", "treatment", "pour", "maintenance")
SCHEDULE_STATUSES = ("planned", "done", "cancelled")

# Molding sand. A batch is judged by its latest test against the ranges it
# declares; moisture and clay are basis points, permeability is the AFS
# number, green strength is deci-kPa so every value stays an integer.
SAND_KINDS = ("green", "resin", "silicate", "core", "facing", "backing")
SAND_BATCH_STATUSES = ("active", "quarantined", "retired")
SAND_EVENT_KINDS = ("prepare", "reclaim", "discard", "adjust")
SAND_VERDICTS = ("in_spec", "out_of_spec")

# Melt chemistry lab. Spectrometer readings are integer ppm per element
# (100 ppm = 1 bp); a heat with a final reading needs a release decision
# before pouring, and an explicit hold always blocks the pour.
SAMPLE_KINDS = ("preliminary", "final")
HEAT_DECISIONS = ("released", "held")
# A single correction addition may not exceed this share of the melt mass.
MAX_CORRECTION_BP = 500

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
COUNT_KINDS = ("material", "tooling", "core", "all")
COUNT_SESSION_STATUSES = ("scheduled", "counting", "investigating", "closed")
COUNT_LINE_STATUSES = ("pending", "counted", "variance", "adjusted", "accepted")
COUNT_ITEM_KINDS = ("material_lot", "tooling", "core_part")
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

# Advanced product quality planning: a programme walks five phases,
# each closed by a gate review. A gate approves only when every
# deliverable of the phase is complete or formally waived; launch
# readiness items gate the move from validation into production.
APQP_PHASES = ("planning", "product_design", "process_design", "validation", "launch")
APQP_STATUSES = ("active", "on_hold", "completed", "cancelled")
APQP_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "active": ("on_hold", "completed", "cancelled"),
    "on_hold": ("active", "cancelled"),
    "completed": (),
    "cancelled": (),
}
DELIVERABLE_STATUSES = ("pending", "in_progress", "complete", "waived")
GATE_DECISIONS = ("approved", "conditional", "rejected")
READINESS_AREAS = ("tooling", "process", "quality", "supply", "training", "documentation")
READINESS_STATUSES = ("open", "ready", "waived")

# Cost of quality: every quality pound lands in one of four buckets.
# Prevention and appraisal are the cost of conformance; internal and
# external failure are the cost of nonconformance. Entries are exact
# cents, voided with a reason rather than deleted, and monthly
# targets judge each bucket on its own.
COQ_CATEGORIES = ("prevention", "appraisal", "internal_failure", "external_failure")
COQ_CONFORMANCE = ("prevention", "appraisal")
COQ_SUBCATEGORIES = (
    "training",
    "process_design",
    "supplier_assurance",
    "inspection",
    "calibration",
    "lab_testing",
    "scrap",
    "rework",
    "sorting",
    "downtime",
    "warranty",
    "returns",
    "complaints",
    "recall",
    "other",
)
COQ_ENTRY_STATUSES = ("recorded", "voided")

# Energy management: a monthly budget per asset judged against the
# metered entries already recorded, an intensity target in milli-kWh
# per tonne of charge, and a periodic review whose actions carry an
# owner, a due date and the saving they are meant to deliver.
ENERGY_REVIEW_STATUSES = ("open", "closed")
ENERGY_ACTION_STATUSES = ("open", "done", "waived")
ENERGY_BUDGET_WARN_BP = 9_000

# Supplier development: a plan per supplier worth improving, visits
# that record what was actually seen, improvement projects with a
# baseline and a target, and a phase-out workflow for suppliers the
# foundry is leaving — notice, last order, replacement and stock
# cover, so an exit never becomes a surprise stoppage.
DEVELOPMENT_PLAN_STATUSES = ("draft", "active", "completed", "cancelled")
VISIT_PURPOSES = ("assessment", "follow_up", "problem_solving", "qualification", "exit")
VISIT_OUTCOMES = ("positive", "mixed", "negative")
IMPROVEMENT_STATUSES = ("open", "in_progress", "completed", "cancelled")
PHASE_OUT_STATUSES = ("planned", "in_progress", "completed", "cancelled")
PHASE_OUT_REASONS = ("quality", "delivery", "cost", "consolidation", "supplier_exit", "other")

# Production planning: a charge profile per part states the charge
# mass per good casting, the melt yield and cores per casting, split
# across charge-material kinds by share. An MRP run explodes open
# orders inside its horizon against material-lot and core stock;
# shortages are exact grams and units, never rounded away.
MRP_RUN_STATUSES = ("draft", "firmed", "cancelled")
REQUIREMENT_KINDS = ("charge_material", "core")

# Capacity simulation: routings state minutes per casting by resource
# kind; resource calendars state hours, working days and efficiency.
# A scenario is a named demand set over a horizon; evaluating it
# snapshots required against available minutes per resource and names
# the bottleneck. Scenarios clone with a demand scale for what-if.
RESOURCE_KINDS = ("melting", "molding", "core_making", "finishing", "inspection", "heat_treatment")
SCENARIO_STATUSES = ("draft", "evaluated", "archived")

# Customer scorecards: one card per customer per month, weighted
# metric scores in basis points. Weights must sum to the whole before
# publishing; the weighted score maps to a letter grade. Actions from
# a published card are tracked to closure.
SCORECARD_METRICS = ("delivery", "quality", "price", "service", "responsiveness")
SCORECARD_STATUSES = ("draft", "published")
SCORECARD_ACTION_STATUSES = ("open", "done", "waived")

# Warranty claims: customer-reported field failures investigated to
# acceptance or rejection. Confirmed quantity never exceeds claimed;
# cost lands only on accepted claims. Pareto by failure mode and
# cost by part/customer drive the analysis.
WARRANTY_STATUSES = ("open", "investigating", "accepted", "rejected", "closed")
FAILURE_MODES = (
    "porosity", "crack", "inclusion", "dimensional", "surface", "leakage",
    "mechanical", "other",
)

# Safe-launch containment: 100% inspection of a part for a customer
# after a launch or escape, with explicit exit criteria (inspected
# quantity and defect ceiling). Exit is gated on the recorded
# inspections, extension needs a reason, escapes are counted apart.
CONTAINMENT_STATUSES = ("active", "exited", "extended")
CONTAINMENT_REASONS = ("new_launch", "customer_escape", "process_change", "supplier_issue")

# OEE: shift records carry planned minutes, ideal cycle and counts;
# downtime events carry planned/unplanned stops by reason. OEE is
# availability x performance x quality in basis points, computed from
# the recorded numbers only.
DOWNTIME_CATEGORIES = ("planned", "unplanned")
DOWNTIME_REASONS = (
    "breakdown", "changeover", "waiting_material", "waiting_cores",
    "quality_hold", "no_operator", "planned_maintenance", "other",
)

# Layered process audit scheduling: each layer/area pair has a
# frequency and a next-due date; completing a check advances the
# schedule. Overdue beyond the grace window escalates. The question
# bank keeps standard questions per layer and area.
LPA_GRACE_DAYS = 3

# Heat-treatment qualification: a furnace is qualified for a cycle
# type until an expiry date; temperature-uniformity (TUS) and
# system-accuracy (SAT) surveys pass only inside tolerance, and a
# failed survey suspends the qualification until a passing re-survey.
HT_CYCLE_TYPES = ("anneal", "normalize", "quench_temper", "stress_relieve", "austemper")
HT_SURVEY_KINDS = ("tus", "sat")
HT_QUAL_STATUSES = ("qualified", "suspended", "expired", "withdrawn")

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
    cleaned = value.strip().lower()
    if cleaned not in allowed:
        raise ValidationError(f"{what} must be one of {', '.join(allowed)}; got {value!r}")
    return cleaned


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
