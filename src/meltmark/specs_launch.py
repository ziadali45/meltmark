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
