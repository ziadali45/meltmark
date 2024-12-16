"""Bundle import for corrective-action sections: supplier cost
claims and 8D reports with their disciplines. Recorded state is
restored by business code; settlements and discipline evidence
are not re-derived on import."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import Handler, recorded_section

CLAIM_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "supplier_claims",
        "supplier_claim",
        (
            _CODE,
            ("supplier_id", "ref", "supplier", "supplier_code"),
            ("category", "member", specs.CLAIM_CATEGORIES, None),
            ("description", "text"),
            ("claimed_cents", "int"),
            ("recovered_cents", "opt_int"),
            ("status", "member", specs.CLAIM_STATUSES, "draft"),
            ("opened_on", "text"),
            ("submitted_on", "opt_text"),
            ("settled_on", "opt_text"),
            ("reference", "text0"),
            _ACTOR,
        ),
    ),
)


EIGHT_D_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "eight_d_reports",
        "eight_d_report",
        (
            _CODE,
            ("title", "text"),
            ("customer_code", "text0"),
            ("part_number", "text0"),
            ("status", "member", specs.EIGHT_D_STATUSES, "open"),
            ("opened_on", "text"),
            ("due_on", "opt_text"),
            ("closed_on", "opt_text"),
            _ACTOR,
        ),
    ),
    recorded_section(
        "eight_d_disciplines",
        "eight_d_discipline",
        (
            _CODE,
            ("report_id", "ref", "eight_d_report", "report_code"),
            ("discipline", "member", specs.EIGHT_D_DISCIPLINES, None),
            ("owner", "text0"),
            ("due_on", "opt_text"),
            ("status", "member", specs.DISCIPLINE_STATUSES, "pending"),
            ("evidence", "text0"),
            ("completed_on", "opt_text"),
            _ACTOR,
        ),
    ),
)
