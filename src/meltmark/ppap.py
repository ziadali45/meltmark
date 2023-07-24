"""PPAP submissions: the element checklist for a part/customer at a
submission level, the warrant disposition, and interim approvals with
an expiry date.

Level 1 needs only the warrant; level 3 (the default) needs every
element present or explicitly not applicable. A submission cannot be
submitted with pending required elements, and approval requires the
customer disposition to be recorded by name."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, parse_date

ELEMENT_STATUSES = ("pending", "present", "not_applicable")


def required_elements(level: int) -> tuple[str, ...]:
    if level == 1:
        return ("part_submission_warrant",)
    if level == 2:
        return (
            "design_records", "dimensional_results", "material_results",
            "part_submission_warrant",
        )  # fmt: skip
    return specs.PPAP_ELEMENTS


def create_submission(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    customer_code: str,
    level: int = 3,
    revision: str = "",
    reason: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "submission code")
    if level not in specs.PPAP_LEVELS:
        raise ValidationError("ppap level must be between 1 and 5")
    with store.audited(actor, "create_ppap", "ppap_submission", code) as entry:
        entry.detail = f"{part_number.strip()} for {customer_code.strip()} level {level}"
        store.insert_unique(
            "INSERT INTO ppap_submissions (code, part_number, revision, "
            "customer_code, level, reason, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, clean_text(part_number, "part number"), revision.strip(),
                clean_text(customer_code, "customer code"), level, reason.strip(),
                entry.actor, utc_now(),
            ),
            "ppap submission",
            code,
        )  # fmt: skip
    return get_submission(store, code)


def get_submission(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM ppap_submissions WHERE code = ?",
        code, "ppap submission", "submission code",
    )  # fmt: skip
    row["elements"] = store.rows(
        "SELECT * FROM ppap_elements WHERE submission_id = ? ORDER BY element",
        (row["id"],),
    )
    done = {e["element"] for e in row["elements"] if e["status"] != "pending"}
    row["missing_elements"] = [
        element for element in required_elements(int(row["level"])) if element not in done
    ]
    return row


def list_submissions(
    store: Store,
    part_number: str | None = None,
    customer_code: str | None = None,
    disposition: str | None = None,
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM ppap_submissions",
        [
            ("part_number = ?", part_number),
            ("customer_code = ?", customer_code),
            specs.member_filter("disposition = ?", disposition, specs.PPAP_STATUSES, "disposition"),
        ],
        "code",
    )


def record_element(
    store: Store,
    actor: str | None,
    code: str,
    submission_code: str,
    element: str,
    status: str = "present",
    reference: str = "",
    notes: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "element code")
    element = specs.check_member(element, specs.PPAP_ELEMENTS, "ppap element")
    status = specs.check_member(status, ELEMENT_STATUSES, "element status")
    if status == "present" and not reference.strip():
        raise ValidationError("a present element needs its document reference")
    with store.audited(actor, "ppap_element", "ppap_submission", submission_code) as entry:
        submission = get_submission(store, submission_code)
        if submission["disposition"] not in ("draft", "rejected"):
            raise ConflictError(f"submission is {submission['disposition']}")
        entry.code = submission["code"]
        entry.detail = f"{element} {status}"
        store.insert_unique(
            "INSERT INTO ppap_elements (code, submission_id, element, status, "
            "reference, notes, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, submission["id"], element, status, reference.strip(),
                notes.strip(), entry.actor, utc_now(),
            ),
            "ppap element",
            code,
        )  # fmt: skip
    return get_submission(store, submission_code)


def submit(
    store: Store, actor: str | None, code: str, submitted_on: str | None = None
) -> dict[str, Any]:
    """Submit to the customer: every required element must be present
    or not applicable first."""
    with store.audited(actor, "submit_ppap", "ppap_submission", code) as entry:
        submission = get_submission(store, code)
        if submission["disposition"] not in ("draft", "rejected"):
            raise ConflictError(f"submission is {submission['disposition']}")
        if submission["missing_elements"]:
            missing = ", ".join(submission["missing_elements"])
            raise ConflictError(f"missing ppap elements: {missing}")
        entry.code = submission["code"]
        entry.detail = f"level {submission['level']}"
        store.conn.execute(
            "UPDATE ppap_submissions SET disposition = 'submitted', submitted_on = ? WHERE id = ?",
            (date_or_today(submitted_on, "submitted on"), submission["id"]),
        )
    return get_submission(store, code)


def disposition(
    store: Store,
    actor: str | None,
    code: str,
    verdict: str,
    disposition_by: str,
    disposition_on: str | None = None,
    interim_until: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record the customer warrant disposition. Interim approval must
    carry its expiry date; full approval clears it."""
    verdict = specs.check_member(verdict, ("approved", "interim", "rejected"), "ppap disposition")
    if verdict == "interim" and not interim_until:
        raise ValidationError("interim approval needs its expiry date")
    until = parse_date(interim_until, "interim until").isoformat() if interim_until else None
    with store.audited(actor, "ppap_disposition", "ppap_submission", code) as entry:
        submission = get_submission(store, code)
        if submission["disposition"] != "submitted":
            raise ConflictError(f"submission is {submission['disposition']}, not submitted")
        entry.code = submission["code"]
        entry.detail = f"{verdict} by {disposition_by.strip()}"
        store.conn.execute(
            "UPDATE ppap_submissions SET disposition = ?, disposition_by = ?, "
            "disposition_on = ?, interim_until = ?, notes = ? WHERE id = ?",
            (
                verdict, clean_text(disposition_by, "disposition by"),
                date_or_today(disposition_on, "disposition on"),
                until if verdict == "interim" else None,
                notes.strip(), submission["id"],
            ),
        )  # fmt: skip
    return get_submission(store, code)


def ppap_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Submissions by disposition, interim approvals expiring within
    30 days or already expired, and drafts with missing elements."""
    day = as_of_date(as_of)
    submissions = [get_submission(store, s["code"]) for s in list_submissions(store)]
    interim = [s for s in submissions if s["disposition"] == "interim"]
    return {
        "as_of": day.isoformat(),
        "submissions_total": len(submissions),
        "by_disposition": {
            status: sum(1 for s in submissions if s["disposition"] == status)
            for status in specs.PPAP_STATUSES
        },
        "interim_expired": [
            s["code"]
            for s in interim
            if s["interim_until"] and parse_date(s["interim_until"], "interim until") < day
        ],
        "interim_expiring_soon": [
            s["code"]
            for s in interim
            if s["interim_until"]
            and day
            <= parse_date(s["interim_until"], "interim until")
            <= day.fromordinal(day.toordinal() + 30)
        ],
        "drafts_missing_elements": {
            s["code"]: s["missing_elements"]
            for s in submissions
            if s["disposition"] == "draft" and s["missing_elements"]
        },
    }
