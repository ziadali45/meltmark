"""Bundle import for customer sections: consignment stock at
customer sites, customer-specific requirements, special
characteristics and supplier PPAP linkage, restored by business
code. Recorded stock events and reviews restore as recorded;
book stock is re-derived, never imported as a balance."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, recorded_section

CONSIGNMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "consignment_accounts",
        "consignment_account",
        (
            _CODE,
            ("customer_code", "text"),
            _PART,
            ("site", "text0"),
            ("unit_price_cents", "int0"),
            ("min_quantity", "int0"),
            ("status", "member", specs.CONSIGNMENT_STATUSES, "active"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "consignment_events",
        "consignment_event",
        (
            _CODE,
            ("account_id", "ref", "consignment_account", "account_code"),
            ("kind", "member", specs.CONSIGNMENT_EVENT_KINDS, None),
            ("quantity", "int"),
            ("event_on", "text"),
            ("reference", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

# Customer-specific requirements, special characteristics and
# supplier PPAP linkage.
REQUIREMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "customer_requirements",
        "customer_requirement",
        (
            _CODE,
            ("customer_id", "ref", "customer", "customer_code"),
            ("category", "member", specs.CSR_CATEGORIES, None),
            ("requirement", "text"),
            ("source_document", "text0"),
            ("implementation", "text0"),
            ("status", "member", specs.CSR_STATUSES, "identified"),
            ("review_due_on", "opt_text"),
            ("last_reviewed_on", "opt_text"),
            _ACTOR,
        ),
    ),
)

CHARACTERISTIC_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "special_characteristics",
        "special_characteristic",
        (
            _CODE,
            ("part_number", "text"),
            ("name", "text"),
            ("class", "member", specs.CHARACTERISTIC_CLASSES, None),
            ("control_method", "member", specs.CONTROL_METHODS, None),
            ("reaction_plan", "member", specs.REACTION_PLANS, None),
            ("specification", "text0"),
            ("source", "text0"),
            ("status", "member", specs.CHARACTERISTIC_STATUSES, "active"),
            _ACTOR,
        ),
    ),
)

SUPPLIER_PPAP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "supplier_ppap_links",
        "supplier_ppap_link",
        (
            _CODE,
            ("supplier_id", "ref", "supplier", "supplier_code"),
            ("submission_id", "opt_ref", "ppap_submission", "submission_code"),
            ("part_number", "text0"),
            ("scope", "member", specs.SUPPLIER_PPAP_SCOPES, None),
            ("status", "member", specs.SUPPLIER_PPAP_STATUSES, "required"),
            ("due_on", "opt_text"),
            ("approved_on", "opt_text"),
            ("expires_on", "opt_text"),
            ("reference", "text0"),
            _ACTOR,
        ),
    ),
)

# Carriers, freight bookings and claims; invoice variance and
# late days are re-derived from the recorded dates and amounts.
FREIGHT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "carriers",
        "carrier",
        (
            _CODE,
            ("name", "text"),
            ("kind", "member", specs.CARRIER_KINDS, "road"),
            ("payment_terms_days", "int0"),
            ("insurance_limit_cents", "int0"),
            ("status", "member", specs.CARRIER_STATUSES, "active"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "freight_bookings",
        "freight_booking",
        (
            _CODE,
            ("carrier_id", "ref", "carrier", "carrier_code"),
            ("origin", "text"),
            ("destination", "text"),
            ("weight_kg", "int"),
            ("quoted_cents", "int"),
            ("invoiced_cents", "opt_int"),
            ("status", "member", specs.FREIGHT_BOOKING_STATUSES, "booked"),
            ("booked_on", "text"),
            ("promised_on", "opt_text"),
            ("delivered_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "freight_claims",
        "freight_claim",
        (
            _CODE,
            ("booking_id", "ref", "freight_booking", "booking_code"),
            ("kind", "member", specs.FREIGHT_CLAIM_KINDS, None),
            ("claimed_cents", "int"),
            ("recovered_cents", "opt_int"),
            ("status", "member", specs.FREIGHT_CLAIM_STATUSES, "open"),
            ("opened_on", "text"),
            ("settled_on", "opt_text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

# Customer quality agreements with clauses and reviews, and
# calibration uncertainty budgets with their components.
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

RETURNABLE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "returnable_types",
        "returnable_type",
        (
            _CODE,
            ("kind", "member", specs.RETURNABLE_KINDS, None),
            ("deposit_cents", "int0"),
            ("owned", "int0"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "returnable_movements",
        "returnable_movement",
        (
            _CODE,
            ("type_id", "ref", "returnable_type", "type_code"),
            ("movement", "member", specs.RETURNABLE_MOVEMENTS, None),
            ("quantity", "int"),
            ("customer_code", "text0"),
            ("moved_on", "text"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

CUSTOMER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    *CONSIGNMENT_SECTIONS,
    *FREIGHT_SECTIONS,
    *RETURNABLE_SECTIONS,
)
