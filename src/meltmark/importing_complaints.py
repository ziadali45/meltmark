"""Bundle import for complaint and layered-audit sections: customer
complaints with their containment and corrective action, and LPA
checks with item results. Recorded state restores as recorded."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import Handler, recorded_section

COMPLAINT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "customer_complaints",
        "customer_complaint",
        (
            _CODE,
            ("customer_code", "text"),
            ("part_number", "text0"),
            ("lot_code", "text0"),
            ("source", "member", specs.COMPLAINT_SOURCES, "customer"),
            ("severity", "member", specs.COMPLAINT_SEVERITIES, "major"),
            ("title", "text"),
            ("description", "text0"),
            ("quantity", "int"),
            ("received_on", "text"),
            ("response_due_on", "text0"),
            ("status", "member", specs.COMPLAINT_STATUSES, "open"),
            ("owner", "text0"),
            ("containment", "text0"),
            ("root_cause", "text0"),
            ("corrective_action", "text0"),
            ("verification", "text0"),
            ("closed_on", "text0"),
            _ACTOR,
        ),
    ),
)


LPA_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "lpa_checks",
        "lpa_check",
        (
            _CODE,
            ("layer", "member", specs.LPA_LAYERS, None),
            ("area", "member", specs.AUDIT_AREAS, None),
            ("auditor", "text"),
            ("checked_on", "text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "lpa_items",
        "lpa_item",
        (
            _CODE,
            ("check_id", "ref", "lpa_check", "check_code"),
            ("question", "text"),
            ("result", "member", specs.LPA_RESULTS, None),
            ("correction", "text0"),
            _ACTOR,
        ),
    ),
)
