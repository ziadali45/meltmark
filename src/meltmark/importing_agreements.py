"""Bundle import for agreement and measurement sections: customer
quality agreements with clauses and reviews, and calibration
uncertainty budgets with their components. Recorded outcomes and
components restore as recorded."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import Handler, recorded_section

AGREEMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "quality_agreements",
        "quality_agreement",
        (
            _CODE,
            ("customer_id", "ref", "customer", "customer_code"),
            ("part_number", "text0"),
            ("title", "text"),
            ("status", "member", specs.AGREEMENT_STATUSES, "draft"),
            ("effective_from", "text"),
            ("effective_to", "opt_text"),
            ("review_due_on", "opt_text"),
            ("owner", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "agreement_clauses",
        "agreement_clause",
        (
            _CODE,
            ("agreement_id", "ref", "quality_agreement", "agreement_code"),
            ("clause_kind", "member", specs.CLAUSE_KINDS, None),
            ("limit_value", "opt_int"),
            ("description", "text0"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "agreement_reviews",
        "agreement_review",
        (
            _CODE,
            ("agreement_id", "ref", "quality_agreement", "agreement_code"),
            ("reviewed_on", "text"),
            ("reviewer", "text"),
            ("outcome", "member", specs.REVIEW_OUTCOMES, None),
            ("measured_ppm", "opt_int"),
            _NOTES,
            _ACTOR,
        ),
    ),
)


UNCERTAINTY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "uncertainty_budgets",
        "uncertainty_budget",
        (
            _CODE,
            ("instrument_id", "ref", "instrument", "instrument_code"),
            ("measured_on", "text"),
            ("measurand", "text"),
            ("coverage_k", "int"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "uncertainty_components",
        "uncertainty_component",
        (
            _CODE,
            ("budget_id", "ref", "uncertainty_budget", "budget_code"),
            ("source", "member", specs.UNCERTAINTY_SOURCES, None),
            ("distribution", "member", specs.UNCERTAINTY_DISTRIBUTIONS, None),
            ("half_width_milli", "int"),
            ("basis", "text0"),
            _ACTOR,
        ),
    ),
)
