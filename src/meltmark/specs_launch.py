"""Launch and improvement vocabularies: APQP, cost of quality,
energy management, supplier development and the operations added
alongside them. Split from specs.py; specs re-exports every name so
callers keep one import home."""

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
    "porosity",
    "crack",
    "inclusion",
    "dimensional",
    "surface",
    "leakage",
    "mechanical",
    "other",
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
    "breakdown",
    "changeover",
    "waiting_material",
    "waiting_cores",
    "quality_hold",
    "no_operator",
    "planned_maintenance",
    "other",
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

# Refractory lining campaigns: a furnace or ladle lining lives for a
# rated number of heats; wear inspections measure remaining thickness
# against a minimum, patches extend life by a declared number of
# heats, and a campaign ends by reline, failure, or withdrawal.
LINING_ASSET_KINDS = ("furnace", "ladle")
LINING_MATERIALS = ("silica", "alumina", "magnesia", "zircon", "castable", "ramming_mix")
LINING_CAMPAIGN_STATUSES = ("active", "relined", "failed", "withdrawn")
LINING_END_REASONS = ("scheduled", "wear_limit", "breakout", "cracking", "contamination")
WEAR_ZONES = ("slag_line", "belly_band", "bottom", "spout", "roof", "sidewall")
PATCH_KINDS = ("gunning", "trowel", "cast_patch", "brick_replacement")

# Process validation: a protocol (IQ/OQ/PQ or run-at-rate) declares
# acceptance criteria before any run; a run records measured values
# against those criteria and passes only when every criterion holds.
# Approval expires, and revalidation is due before the expiry date.
VALIDATION_KINDS = ("iq", "oq", "pq", "run_at_rate")
VALIDATION_STATUSES = ("draft", "approved", "expired", "superseded", "withdrawn")
CRITERION_KINDS = ("min", "max", "range", "equals")
VALIDATION_RUN_RESULTS = ("pass", "fail")

# Shift handover: the outgoing shift records open items by area and
# severity; the incoming shift acknowledges each item or carries it
# forward, and a handover closes only when every item is resolved or
# explicitly carried into the next handover.
HANDOVER_AREAS = (
    "melting",
    "moulding",
    "core_shop",
    "pouring",
    "finishing",
    "quality",
    "maintenance",
)
HANDOVER_SEVERITIES = ("info", "attention", "urgent")
HANDOVER_ITEM_STATUSES = ("open", "acknowledged", "resolved", "carried")
HANDOVER_STATUSES = ("open", "acknowledged", "closed")

# Carbon accounting: each energy source carries a dated emission
# factor in grams of CO2 per kWh; period reports price recorded
# milli-kWh at the factor in force and divide by good tonnes poured.
CARBON_SOURCES = ("grid", "natural_gas", "diesel", "coke", "renewable")

# Customer quality agreements: a signed agreement per customer (and
# optionally part) carries clauses with numeric limits where the
# clause is measurable, and periodic reviews judge measured quality
# against those limits. Only an active agreement covers a shipment.
AGREEMENT_STATUSES = ("draft", "active", "expired", "superseded")
AGREEMENT_TRANSITIONS = {
    "draft": ("active", "superseded"),
    "active": ("expired", "superseded"),
    "expired": (),
    "superseded": (),
}
CLAUSE_KINDS = (
    "ppm_limit",
    "response_hours",
    "containment_hours",
    "certification",
    "traceability",
    "audit_right",
    "change_notification_days",
)
# Clause kinds whose limit is a number the review can judge against.
MEASURABLE_CLAUSES = ("ppm_limit", "response_hours", "containment_hours")
REVIEW_OUTCOMES = ("compliant", "action_required", "breach")

# Calibration uncertainty budgets (GUM): each component carries a
# half-width in the instrument's milli-units and a distribution whose
# divisor turns it into a standard uncertainty. Normal components are
# quoted at k=2, rectangular and triangular bounds divide by sqrt(3)
# and sqrt(6). The expanded uncertainty (k=2) is judged against the
# instrument tolerance as a test uncertainty ratio.
UNCERTAINTY_SOURCES = (
    "reference_standard",
    "repeatability",
    "resolution",
    "temperature",
    "drift",
    "operator",
    "linearity",
    "hysteresis",
)
UNCERTAINTY_DISTRIBUTIONS = ("normal", "rectangular", "triangular")
# Squared divisors as exact fractions (numerator, denominator):
# normal k=2 -> 4, rectangular -> 3, triangular -> 6.
DISTRIBUTION_DIVISOR_SQUARED = {"normal": 4, "rectangular": 3, "triangular": 6}
# A TUR of 4:1 or better is the conventional adequacy line.
TUR_ADEQUATE_BP = 40_000

# Moulding line balancing: stations carry a cycle time and crew; the
# balance judges station load against takt (available seconds over
# demanded molds) and names the bottleneck. A station loaded past
# takt cannot meet demand however the rest of the line performs.
LINE_STATUSES = ("active", "maintenance", "retired")
STATION_KINDS = (
    "pattern_change",
    "sand_fill",
    "compaction",
    "core_setting",
    "closing",
    "inspection",
    "transfer",
)

# Supplier PPAP linkage: a supplier's material or process feeding a
# part needs its own PPAP evidence linked to the customer submission.
# A supplier with open purchase orders and no approved link is a
# launch risk the report names.
SUPPLIER_PPAP_STATUSES = ("required", "received", "approved", "rejected", "expired")
SUPPLIER_PPAP_SCOPES = ("material", "process", "subcomponent", "service")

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

# Special characteristics: the product/process features whose
# variation can affect safety, compliance, fit or function. Critical
# (CC) and significant (SC) characteristics need a declared control
# method and a reaction plan; the register is what PPAP and control
# plans are checked against.
CHARACTERISTIC_CLASSES = ("critical", "significant", "major", "minor")
CHARACTERISTIC_STATUSES = ("active", "retired")

# Customer-specific requirements: each customer's additions to the
# quality system, where they are implemented, and when they were last
# reviewed against the customer's current manual. An unimplemented
# or overdue CSR is an audit finding in waiting.
CSR_CATEGORIES = (
    "quality_system",
    "ppap",
    "traceability",
    "labelling",
    "packaging",
    "audit",
    "notification",
    "other",
)
CSR_STATUSES = ("identified", "implemented", "verified", "waived")

# First-article inspection: a full dimensional layout of the first
# casting off a new or changed pattern, judged dimension by
# dimension in micrometres. Disposition needs every dimension
# measured; a failed dimension blocks acceptance.
FAI_REASONS = ("new_pattern", "pattern_change", "process_change", "periodic", "customer_request")
FAI_DISPOSITIONS = ("open", "accepted", "rejected", "conditional")

# 8D problem solving: eight disciplines from team formation to
# congratulating the team, each owned and dated. A report cannot
# close with a discipline incomplete; D3 containment and D5
# corrective action are the steps customers audit hardest.
EIGHT_D_DISCIPLINES = (
    "d1_team",
    "d2_problem",
    "d3_containment",
    "d4_root_cause",
    "d5_corrective_action",
    "d6_validation",
    "d7_prevention",
    "d8_closure",
)
EIGHT_D_STATUSES = ("open", "in_progress", "closed")
DISCIPLINE_STATUSES = ("pending", "complete")

# Supplier cost recovery: sorting, rework, scrap and line-stop
# costs caused by nonconforming supply, claimed back with evidence.
# A claim moves draft -> submitted -> accepted/rejected -> settled;
# settlement records what was actually recovered, not what was asked.
CLAIM_CATEGORIES = ("sorting", "rework", "scrap", "line_stop", "freight", "other")
CLAIM_STATUSES = ("draft", "submitted", "accepted", "rejected", "settled")

# Deviation requests: permission to ship product that does not fully
# meet specification, for a bounded quantity and period, with the
# customer's written decision. An expired deviation still being used
# is an escape, so expiry is reported, not assumed.
DEVIATION_STATUSES = ("requested", "approved", "rejected", "expired", "closed")

# Sampling severity switching (ISO 2859 style): two rejections in
# five lots tightens inspection, sustained acceptance relaxes it.
# The state is per inspection plan and changes only on recorded
# lot outcomes, never by editing the severity directly.
SWITCHING_SEVERITIES = ("normal", "tightened", "reduced")

# Sample casting trials: prototype pours judged by the customer
# before production release. A rejected trial keeps its findings;
# approval is what allows the part into production planning.
TRIAL_STATUSES = ("planned", "poured", "submitted", "approved", "rejected")

# Melt treatments: inoculation and nodularisation additions whose
# effect fades with holding time. A treatment poured after its fade
# window is a quality risk, so the window is recorded with it.
MELT_TREATMENT_KINDS = ("inoculation", "nodularisation", "degassing", "fluxing", "grain_refining")

# Weld repair of castings: permitted only under a qualified
# procedure, and the repair is not complete until post-weld
# inspection passes. Customer approval is recorded where the
# drawing requires it.
WELD_REPAIR_STATUSES = ("planned", "welded", "inspected", "accepted", "rejected")
