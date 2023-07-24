"""Customer complaints: intake with severity and response due date,
then the disciplined path containment, root cause, corrective action,
verification and closure. Each step needs its evidence note; a
critical complaint needs containment before anything else."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    date_or_today,
    parse_date,
    require_non_negative,
)

_STEP_FIELDS = {
    "containment": "containment",
    "root_cause": "root_cause",
    "corrective_action": "corrective_action",
    "verification": "verification",
}
_NEXT = {
    "open": "containment",
    "containment": "root_cause",
    "root_cause": "corrective_action",
    "corrective_action": "verification",
    "verification": "closed",
}


def raise_complaint(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    title: str,
    source: str = "customer",
    severity: str = "major",
    part_number: str = "",
    lot_code: str = "",
    description: str = "",
    quantity: int = 0,
    received_on: str | None = None,
    response_due_on: str | None = None,
    owner: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "complaint code")
    source = specs.check_member(source, specs.COMPLAINT_SOURCES, "complaint source")
    severity = specs.check_member(severity, specs.COMPLAINT_SEVERITIES, "complaint severity")
    require_non_negative(quantity, "quantity")
    due = parse_date(response_due_on, "response due on").isoformat() if response_due_on else None
    with store.audited(actor, "raise_complaint", "customer_complaint", code) as entry:
        entry.detail = f"{customer_code.strip()} {severity}: {title.strip()}"
        store.insert_unique(
            "INSERT INTO customer_complaints (code, customer_code, part_number, "
            "lot_code, source, severity, title, description, quantity, "
            "received_on, response_due_on, owner, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, clean_text(customer_code, "customer code"),
                part_number.strip(), lot_code.strip(), source, severity,
                clean_text(title, "complaint title"), description.strip(),
                quantity, date_or_today(received_on, "received on"), due,
                owner.strip(), entry.actor, utc_now(),
            ),
            "customer complaint",
            code,
        )  # fmt: skip
    return get_complaint(store, code)


def get_complaint(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM customer_complaints WHERE code = ?",
        code, "customer complaint", "complaint code",
    )  # fmt: skip


def list_complaints(
    store: Store,
    customer_code: str | None = None,
    status: str | None = None,
    severity: str | None = None,
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM customer_complaints",
        [
            ("customer_code = ?", customer_code),
            specs.member_filter("status = ?", status, specs.COMPLAINT_STATUSES, "status"),
            specs.member_filter("severity = ?", severity, specs.COMPLAINT_SEVERITIES, "severity"),
        ],
        "received_on, code",
    )


def advance_complaint(
    store: Store,
    actor: str | None,
    code: str,
    step: str,
    evidence: str,
    closed_on: str | None = None,
) -> dict[str, Any]:
    """Move one step along the path, recording its evidence. Steps
    cannot be skipped; closure needs verification evidence first."""
    if step not in specs.COMPLAINT_STATUSES or step == "open":
        raise ValidationError(f"unknown complaint step: {step!r}")
    if not evidence.strip():
        raise ValidationError(f"{step} needs an evidence note")
    with store.audited(actor, "advance_complaint", "customer_complaint", code) as entry:
        complaint = get_complaint(store, code)
        expected = _NEXT.get(complaint["status"])
        if expected is None:
            raise ConflictError(f"complaint {complaint['code']} is closed")
        if step != expected:
            raise ConflictError(f"complaint is at {complaint['status']}; next step is {expected}")
        entry.code = complaint["code"]
        entry.detail = f"{step}: {evidence.strip()}"
        if step == "closed":
            store.conn.execute(
                "UPDATE customer_complaints SET status = 'closed', closed_on = ? WHERE id = ?",
                (date_or_today(closed_on, "closed on"), complaint["id"]),
            )
        else:
            field = _STEP_FIELDS[step]
            store.conn.execute(
                f"UPDATE customer_complaints SET status = ?, {field} = ? WHERE id = ?",
                (step, evidence.strip(), complaint["id"]),
            )
    return get_complaint(store, code)


def complaint_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Open complaints by status and severity, response overdue,
    repeat parts, and average days to close."""
    day = as_of_date(as_of)
    complaints = list_complaints(store)
    open_rows = [c for c in complaints if c["status"] != "closed"]
    closed = [c for c in complaints if c["status"] == "closed" and c["closed_on"]]
    close_days = [
        (parse_date(c["closed_on"], "closed on") - parse_date(c["received_on"], "received on")).days
        for c in closed
    ]
    part_counts: dict[str, int] = {}
    for complaint in complaints:
        if complaint["part_number"]:
            part_counts[complaint["part_number"]] = part_counts.get(complaint["part_number"], 0) + 1
    return {
        "as_of": day.isoformat(),
        "complaints_total": len(complaints),
        "open_by_status": {
            status: sum(1 for c in open_rows if c["status"] == status)
            for status in specs.COMPLAINT_STATUSES
            if status != "closed"
        },
        "open_by_severity": {
            severity: sum(1 for c in open_rows if c["severity"] == severity)
            for severity in specs.COMPLAINT_SEVERITIES
        },
        "response_overdue": [
            c["code"]
            for c in open_rows
            if c["response_due_on"]
            and parse_date(c["response_due_on"], "response due on") < day
            and c["status"] == "open"
        ],
        "critical_open": [c["code"] for c in open_rows if c["severity"] == "critical"],
        "repeat_parts": sorted(part for part, count in part_counts.items() if count > 1),
        "average_days_to_close": (
            round(sum(close_days) / len(close_days), 1) if close_days else None
        ),
    }
