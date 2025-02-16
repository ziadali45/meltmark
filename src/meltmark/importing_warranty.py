"""Bundle import for warranty and containment sections: customer
warranty claims, and the containment plans with their inspection
lots that hold suspect stock at the customer."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, recorded_section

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
