"""Bundle import for inspection-control sections: sampling severity
switching state with its outcomes, and deviation requests against
customer requirements. Recorded severities and decisions restore
as recorded, without replaying the switching rules."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import Handler, recorded_section

SWITCHING_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "inspection_switching",
        "inspection_switching",
        (
            ("plan_id", "ref", "inspection_plan", "plan_code"),
            ("severity", "member", specs.SWITCHING_SEVERITIES, "normal"),
            ("consecutive_accepts", "int"),
            ("recent_outcomes", "text0"),
            ("updated_on", "text"),
            _ACTOR,
        ),
        audit_field="plan_code",
    ),
    recorded_section(
        "switching_outcomes",
        "switching_outcome",
        (
            _CODE,
            ("plan_id", "ref", "inspection_plan", "plan_code"),
            ("outcome", "member", ("accepted", "rejected"), None),
            ("severity_before", "member", specs.SWITCHING_SEVERITIES, "normal"),
            ("severity_after", "member", specs.SWITCHING_SEVERITIES, "normal"),
            ("recorded_on", "text"),
            _ACTOR,
        ),
    ),
)


DEVIATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "deviation_requests",
        "deviation_request",
        (
            _CODE,
            ("customer_id", "ref", "customer", "customer_code"),
            ("part_number", "text"),
            ("description", "text"),
            ("reason", "text0"),
            ("quantity_limit", "int"),
            ("quantity_used", "int"),
            ("status", "member", specs.DEVIATION_STATUSES, "requested"),
            ("requested_on", "text"),
            ("decided_on", "opt_text"),
            ("decided_by", "text0"),
            ("expires_on", "opt_text"),
            _ACTOR,
        ),
    ),
)
