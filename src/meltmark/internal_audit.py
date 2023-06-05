"""Internal audit programme: scheduled audits by area, findings graded
major, minor, observation or positive, corrective actions with owners
and due dates, and follow-up verification by someone other than the
action owner.

An auditor may not audit their own area responsibility: auditor and
auditee must differ. A major finding needs an agreed action before
the audit can complete."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date


def schedule_audit(
    store: Store,
    actor: str | None,
    code: str,
    area: str,
    title: str,
    auditor: str,
    scheduled_on: str,
    auditee: str = "",
    scope: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "audit code")
    area = specs.check_member(area, specs.AUDIT_AREAS, "audit area")
    auditor = clean_text(auditor, "auditor")
    if auditee.strip() and auditor.lower() == auditee.strip().lower():
        raise ConflictError("the auditor cannot audit their own area")
    day = parse_date(scheduled_on, "scheduled on").isoformat()
    with store.audited(actor, "schedule_audit", "internal_audit", code) as entry:
        entry.detail = f"{area} {title.strip()}"
        store.insert_unique(
            "INSERT INTO internal_audits (code, area, title, auditor, auditee, "
            "scheduled_on, scope, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, area, clean_text(title, "audit title"), auditor,
                auditee.strip(), day, scope.strip(), entry.actor, utc_now(),
            ),
            "internal audit",
            code,
        )  # fmt: skip
    return get_audit(store, code)


def get_audit(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM internal_audits WHERE code = ?", code, "internal audit", "audit code"
    )
    row["findings"] = store.rows(
        "SELECT * FROM audit_findings WHERE audit_id = ? ORDER BY grade, code",
        (row["id"],),
    )
    return row


def list_audits(
    store: Store, area: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM internal_audits",
        [
            specs.member_filter("area = ?", area, specs.AUDIT_AREAS, "audit area"),
            specs.member_filter("status = ?", status, specs.AUDIT_STATUSES, "status"),
        ],
        "scheduled_on, code",
    )


def start_audit(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.audited(actor, "start_audit", "internal_audit", code) as entry:
        audit = get_audit(store, code)
        if audit["status"] != "scheduled":
            raise ConflictError(f"audit {audit['code']} is {audit['status']}, not scheduled")
        entry.code = audit["code"]
        entry.detail = audit["area"]
        store.conn.execute(
            "UPDATE internal_audits SET status = 'in_progress' WHERE id = ?", (audit["id"],)
        )
    return get_audit(store, code)


def add_finding(
    store: Store,
    actor: str | None,
    code: str,
    audit_code: str,
    grade: str,
    description: str,
    clause: str = "",
    evidence: str = "",
    action: str = "",
    owner: str = "",
    due_on: str | None = None,
) -> dict[str, Any]:
    """Record one finding. Major and minor findings need an agreed
    action, owner and due date; observations and positives do not."""
    code = clean_code(code, "finding code")
    grade = specs.check_member(grade, specs.FINDING_GRADES, "finding grade")
    if grade in ("major", "minor") and not (action.strip() and owner.strip() and due_on):
        raise ValidationError(f"{grade} findings need an action, owner and due date")
    due = parse_date(due_on, "due on").isoformat() if due_on else None
    status = "action_agreed" if action.strip() else "open"
    with store.audited(actor, "audit_finding", "internal_audit", audit_code) as entry:
        audit = get_audit(store, audit_code)
        if audit["status"] not in ("scheduled", "in_progress"):
            raise ConflictError(f"audit {audit['code']} is {audit['status']}")
        entry.code = audit["code"]
        entry.detail = f"{grade}: {description.strip()}"
        store.insert_unique(
            "INSERT INTO audit_findings (code, audit_id, grade, clause, description, "
            "evidence, action, owner, due_on, status, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, audit["id"], grade, clause.strip(),
                clean_text(description, "finding description"), evidence.strip(),
                action.strip(), owner.strip(), due, status, entry.actor, utc_now(),
            ),
            "audit finding",
            code,
        )  # fmt: skip
    return get_finding(store, code)


def get_finding(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT f.*, a.code AS audit_code, a.area FROM audit_findings f "
        "JOIN internal_audits a ON a.id = f.audit_id WHERE f.code = ?",
        code,
        "audit finding",
        "finding code",
    )
