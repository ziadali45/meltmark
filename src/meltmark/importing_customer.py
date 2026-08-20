"""Bundle import for customer sections: consignment stock at
customer sites, customer-specific requirements, special
characteristics and supplier PPAP linkage, restored by business
code. Recorded stock events and reviews restore as recorded;
book stock is re-derived, never imported as a balance."""

from meltmark import specs
from meltmark.bundle_rows import APPROVED_ON_FIELD as _APPROVED_ON
from meltmark.bundle_rows import CUSTOMER_CODE0_FIELD as _CUSTOMER_CODE0
from meltmark.bundle_rows import CUSTOMER_CODE_FIELD as _CUSTOMER_CODE
from meltmark.bundle_rows import CUSTOMER_FIELD as _CUSTOMER
from meltmark.bundle_rows import DESCRIPTION0_FIELD as _DESCRIPTION0
from meltmark.bundle_rows import EXPIRES_FIELD as _EXPIRES
from meltmark.bundle_rows import MEASURED_FIELD as _MEASURED
from meltmark.bundle_rows import PART0_FIELD as _PART0
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import REVIEW_DUE_FIELD as _REVIEW_DUE
from meltmark.bundle_rows import REVIEWED_FIELD as _REVIEWED
from meltmark.bundle_rows import SUPPLIER_FIELD as _SUPPLIER
from meltmark.bundle_rows import Handler, coded_section, event_section

CONSIGNMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "consignment_accounts",
        "consignment_account",
        (
            _CUSTOMER_CODE,
            _PART,
            ("site", "text0"),
            ("unit_price_cents", "int0"),
            ("min_quantity", "int0"),
            ("status", "member", specs.CONSIGNMENT_STATUSES, "active"),
        ),
    ),
    coded_section(
        "consignment_events",
        "consignment_event",
        (
            ("account_id", "ref", "consignment_account", "account_code"),
            ("kind", "member", specs.CONSIGNMENT_EVENT_KINDS, None),
            ("quantity", "int"),
            ("event_on", "text"),
            ("reference", "text0"),
        ),
    ),
)

# Customer-specific requirements, special characteristics and
# supplier PPAP linkage.
REQUIREMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "customer_requirements",
        "customer_requirement",
        (
            _CUSTOMER,
            ("category", "member", specs.CSR_CATEGORIES, None),
            ("requirement", "text"),
            ("source_document", "text0"),
            ("implementation", "text0"),
            ("status", "member", specs.CSR_STATUSES, "identified"),
            _REVIEW_DUE,
            ("last_reviewed_on", "opt_text"),
        ),
    ),
)

CHARACTERISTIC_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "special_characteristics",
        "special_characteristic",
        (
            _PART,
            ("name", "text"),
            ("class", "member", specs.CHARACTERISTIC_CLASSES, None),
            ("control_method", "member", specs.CONTROL_METHODS, None),
            ("reaction_plan", "member", specs.REACTION_PLANS, None),
            ("specification", "text0"),
            ("source", "text0"),
            ("status", "member", specs.CHARACTERISTIC_STATUSES, "active"),
        ),
    ),
)

SUPPLIER_PPAP_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "supplier_ppap_links",
        "supplier_ppap_link",
        (
            _SUPPLIER,
            ("submission_id", "opt_ref", "ppap_submission", "submission_code"),
            _PART0,
            ("scope", "member", specs.SUPPLIER_PPAP_SCOPES, None),
            ("status", "member", specs.SUPPLIER_PPAP_STATUSES, "required"),
            ("due_on", "opt_text"),
            _APPROVED_ON,
            _EXPIRES,
            ("reference", "text0"),
        ),
    ),
)

# Carriers, freight bookings and claims; invoice variance and
# late days are re-derived from the recorded dates and amounts.
FREIGHT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "carriers",
        "carrier",
        (
            ("name", "text"),
            ("kind", "member", specs.CARRIER_KINDS, "road"),
            ("payment_terms_days", "int0"),
            ("insurance_limit_cents", "int0"),
            ("status", "member", specs.CARRIER_STATUSES, "active"),
        ),
    ),
    coded_section(
        "freight_bookings",
        "freight_booking",
        (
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
        ),
    ),
    coded_section(
        "freight_claims",
        "freight_claim",
        (
            ("booking_id", "ref", "freight_booking", "booking_code"),
            ("kind", "member", specs.FREIGHT_CLAIM_KINDS, None),
            ("claimed_cents", "int"),
            ("recovered_cents", "opt_int"),
            ("status", "member", specs.FREIGHT_CLAIM_STATUSES, "open"),
            ("opened_on", "text"),
            ("settled_on", "opt_text"),
        ),
    ),
)

# Customer quality agreements with clauses and reviews, and
# calibration uncertainty budgets with their components.
AGREEMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    event_section(
        "quality_agreements",
        "quality_agreement",
        (
            _CUSTOMER,
            _PART0,
            ("title", "text"),
            ("status", "member", specs.AGREEMENT_STATUSES, "draft"),
            ("effective_from", "text"),
            ("effective_to", "opt_text"),
            _REVIEW_DUE,
            ("owner", "text0"),
        ),
    ),
    event_section(
        "agreement_clauses",
        "agreement_clause",
        (
            ("agreement_id", "ref", "quality_agreement", "agreement_code"),
            ("clause_kind", "member", specs.CLAUSE_KINDS, None),
            ("limit_value", "opt_int"),
            _DESCRIPTION0,
        ),
    ),
    coded_section(
        "agreement_reviews",
        "agreement_review",
        (
            ("agreement_id", "ref", "quality_agreement", "agreement_code"),
            _REVIEWED,
            ("reviewer", "text"),
            ("outcome", "member", specs.REVIEW_OUTCOMES, None),
            ("measured_ppm", "opt_int"),
        ),
    ),
)

UNCERTAINTY_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "uncertainty_budgets",
        "uncertainty_budget",
        (
            ("instrument_id", "ref", "instrument", "instrument_code"),
            _MEASURED,
            ("measurand", "text"),
            ("coverage_k", "int"),
        ),
    ),
    event_section(
        "uncertainty_components",
        "uncertainty_component",
        (
            ("budget_id", "ref", "uncertainty_budget", "budget_code"),
            ("source", "member", specs.UNCERTAINTY_SOURCES, None),
            ("distribution", "member", specs.UNCERTAINTY_DISTRIBUTIONS, None),
            ("half_width_milli", "int"),
            ("basis", "text0"),
        ),
    ),
)

RETURNABLE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    coded_section(
        "returnable_types",
        "returnable_type",
        (
            ("kind", "member", specs.RETURNABLE_KINDS, None),
            ("deposit_cents", "int0"),
            ("owned", "int0"),
        ),
    ),
    coded_section(
        "returnable_movements",
        "returnable_movement",
        (
            ("type_id", "ref", "returnable_type", "type_code"),
            ("movement", "member", specs.RETURNABLE_MOVEMENTS, None),
            ("quantity", "int"),
            _CUSTOMER_CODE0,
            ("moved_on", "text"),
        ),
    ),
)

CUSTOMER_SECTIONS: tuple[tuple[str, Handler], ...] = (
    *CONSIGNMENT_SECTIONS,
    *FREIGHT_SECTIONS,
    *RETURNABLE_SECTIONS,
)
