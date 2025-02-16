"""Bundle import for customer-quality sections: customer-specific
requirements, special characteristics and supplier PPAP linkage.
Recorded state is restored by business code without re-applying
the reviews or approvals that produced it."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import Handler, recorded_section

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
