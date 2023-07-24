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
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, parse_date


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


def complete_audit(
    store: Store, actor: str | None, code: str, completed_on: str | None = None
) -> dict[str, Any]:
    """Complete an audit. Major findings must have agreed actions;
    an audit with no findings at all is refused as unrecorded work."""
    with store.audited(actor, "complete_audit", "internal_audit", code) as entry:
        audit = get_audit(store, code)
        if audit["status"] not in ("scheduled", "in_progress"):
            raise ConflictError(f"audit {audit['code']} is {audit['status']}")
        if not audit["findings"]:
            raise ConflictError("record findings before completing the audit")
        majors = [f for f in audit["findings"] if f["grade"] == "major"]
        entry.code = audit["code"]
        entry.detail = f"{len(audit['findings'])} findings, {len(majors)} major"
        store.conn.execute(
            "UPDATE internal_audits SET status = 'completed', completed_on = ? WHERE id = ?",
            (date_or_today(completed_on, "completed on"), audit["id"]),
        )
    return get_audit(store, code)


def verify_finding(
    store: Store,
    actor: str | None,
    code: str,
    verified_by: str,
    verified_on: str | None = None,
) -> dict[str, Any]:
    """Follow-up verification closes a finding; the verifier may not
    be the action owner."""
    verifier = clean_text(verified_by, "verified by")
    with store.audited(actor, "verify_finding", "internal_audit", code) as entry:
        finding = get_finding(store, code)
        if finding["status"] == "verified_closed":
            raise ConflictError(f"finding {finding['code']} is already verified closed")
        if finding["owner"] and verifier.lower() == finding["owner"].lower():
            raise ConflictError("the action owner cannot verify their own finding")
        entry.code = finding["audit_code"]
        entry.detail = f"{finding['code']} verified by {verifier}"
        store.conn.execute(
            "UPDATE audit_findings SET status = 'verified_closed', verified_by = ?, "
            "verified_on = ? WHERE id = ?",
            (
                verifier,
                date_or_today(verified_on, "verified on"),
                finding["id"],
            ),
        )
    return get_finding(store, code)


def audit_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Programme picture: coverage by area this year, open findings by
    grade, overdue actions, and audits scheduled but not done."""
    day = as_of_date(as_of)
    audits = list_audits(store)
    findings = store.rows(
        "SELECT f.*, a.code AS audit_code, a.area FROM audit_findings f "
        "JOIN internal_audits a ON a.id = f.audit_id ORDER BY f.code"
    )
    open_findings = [f for f in findings if f["status"] != "verified_closed"]
    overdue = [
        f["code"] for f in open_findings if f["due_on"] and parse_date(f["due_on"], "due on") < day
    ]
    covered = sorted(
        {
            a["area"]
            for a in audits
            if a["status"] == "completed"
            and a["completed_on"]
            and a["completed_on"][:4] == str(day.year)
        }
    )
    return {
        "as_of": day.isoformat(),
        "audits_total": len(audits),
        "audits_by_status": {
            status: sum(1 for a in audits if a["status"] == status)
            for status in specs.AUDIT_STATUSES
        },
        "areas_covered_this_year": covered,
        "areas_not_covered": [a for a in specs.AUDIT_AREAS if a not in covered],
        "open_findings_by_grade": {
            grade: sum(1 for f in open_findings if f["grade"] == grade)
            for grade in specs.FINDING_GRADES
        },
        "overdue_actions": overdue,
        "scheduled_overdue": [
            a["code"]
            for a in audits
            if a["status"] == "scheduled" and parse_date(a["scheduled_on"], "scheduled on") < day
        ],
        "repeat_clauses": sorted(
            {
                f["clause"]
                for f in findings
                if f["clause"]
                and sum(1 for other in findings if other["clause"] == f["clause"]) > 1
            }
        ),
        "major_open": [f["code"] for f in open_findings if f["grade"] == "major"],
    }


def next_audits(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """The next scheduled audit per area, and areas with nothing
    scheduled — the programme gap a coordinator plans from."""
    day = as_of_date(as_of)
    scheduled = [a for a in list_audits(store) if a["status"] == "scheduled"]
    upcoming: dict[str, dict[str, Any]] = {}
    for audit in scheduled:
        current = upcoming.get(audit["area"])
        if current is None or audit["scheduled_on"] < current["scheduled_on"]:
            upcoming[audit["area"]] = {
                "code": audit["code"],
                "scheduled_on": audit["scheduled_on"],
                "auditor": audit["auditor"],
                "days_until": (parse_date(audit["scheduled_on"], "scheduled on") - day).days,
            }
    return {
        "as_of": day.isoformat(),
        "next_by_area": upcoming,
        "areas_unscheduled": [a for a in specs.AUDIT_AREAS if a not in upcoming],
    }
