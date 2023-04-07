"""Supplier quality: audits, the approved supplier list, corrective
actions on the 8D spine, and scorecards computed from what actually
arrived, when, and at what price.

The approved list gates sending purchase orders once a supplier has
approval records; suppliers never assessed keep working, so the list
can be adopted supplier by supplier. Suspended, removed and expired
approvals block; conditional approval lets orders flow while the
corrective action runs."""

from typing import Any

from meltmark import specs, suppliers
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import as_of_date, clean_code, date_or_today, parse_date


def record_audit(
    store: Store,
    actor: str | None,
    code: str,
    supplier_code: str,
    score_bp: int,
    result: str,
    audited_on: str | None = None,
    auditor: str = "",
    findings: str = "",
    next_due_on: str | None = None,
) -> dict[str, Any]:
    """Record a supplier audit. Score is basis points of 100%; the
    result must agree with it loosely: fail below 60, pass at 80+."""
    code = clean_code(code, "audit code")
    result = specs.check_member(result, specs.AUDIT_RESULTS, "audit result")
    if not 0 <= score_bp <= 10_000:
        raise ValidationError(f"audit score must be 0..10000 bp, got {score_bp}")
    if result == "pass" and score_bp < 8000:
        raise ValidationError("a passing audit needs a score of at least 80%")
    if result == "fail" and score_bp >= 6000:
        raise ValidationError("a failing audit scores below 60%; use conditional")
    day = date_or_today(audited_on, "audited on")
    due = parse_date(next_due_on, "next due on").isoformat() if next_due_on else None
    with store.audited(actor, "audit", "supplier", supplier_code) as entry:
        supplier = suppliers.get_supplier(store, supplier_code)
        entry.code = supplier["code"]
        entry.detail = f"audit {result} score={score_bp}bp"
        store.insert_unique(
            "INSERT INTO supplier_audits (code, supplier_id, audited_on, auditor, "
            "score_bp, result, findings, next_due_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, supplier["id"], day, auditor.strip(), score_bp, result,
                findings.strip(), due, entry.actor, utc_now(),
            ),
            "supplier audit",
            code,
        )  # fmt: skip
    return get_audit(store, code)


def get_audit(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT a.*, s.code AS supplier_code FROM supplier_audits a "
        "JOIN suppliers s ON s.id = a.supplier_id WHERE a.code = ?",
        code,
        "supplier audit",
        "audit code",
    )


def list_audits(
    store: Store, supplier_code: str | None = None, result: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT a.*, s.code AS supplier_code FROM supplier_audits a "
        "JOIN suppliers s ON s.id = a.supplier_id",
        [
            ("s.code = ?", clean_code(supplier_code, "supplier code") if supplier_code else None),
            specs.member_filter("a.result = ?", result, specs.AUDIT_RESULTS, "audit result"),
        ],
        "a.audited_on DESC, a.code",
    )


def latest_audit(store: Store, supplier_id: int) -> dict[str, Any] | None:
    return store.one(
        "SELECT * FROM supplier_audits WHERE supplier_id = ? "
        "ORDER BY audited_on DESC, id DESC LIMIT 1",
        (supplier_id,),
    )


def approve_supplier(
    store: Store,
    actor: str | None,
    code: str,
    supplier_code: str,
    scope: str = "all",
    status: str = "approved",
    approved_on: str | None = None,
    expires_on: str | None = None,
    approved_by: str = "",
    reason: str = "",
) -> dict[str, Any]:
    """Put a supplier on the approved list for a scope (all material
    or one kind), or record a conditional/suspended standing. One
    live record per supplier and scope; supersede by changing it."""
    code = clean_code(code, "approval code")
    scope = specs.check_member(scope, specs.APPROVAL_SCOPES, "approval scope")
    status = specs.check_member(status, specs.APPROVAL_STATUSES, "approval status")
    day = date_or_today(approved_on, "approved on")
    expiry = parse_date(expires_on, "expires on").isoformat() if expires_on else None
    if expiry and expiry < day:
        raise ValidationError("approval expiry is before its approval date")
    with store.audited(actor, "approve", "supplier", supplier_code) as entry:
        supplier = suppliers.get_supplier(store, supplier_code)
        existing = store.one(
            "SELECT code FROM supplier_approvals WHERE supplier_id = ? AND scope = ? "
            "AND status != 'removed'",
            (supplier["id"], scope),
        )
        if existing:
            raise ConflictError(
                f"supplier {supplier['code']} already has approval {existing['code']} "
                f"for scope {scope}; change its status instead"
            )
        entry.code = supplier["code"]
        entry.detail = f"{status} scope={scope}"
        store.insert_unique(
            "INSERT INTO supplier_approvals (code, supplier_id, scope, status, "
            "approved_on, expires_on, approved_by, reason, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, supplier["id"], scope, status, day, expiry,
                approved_by.strip() or entry.actor, reason.strip(), entry.actor, utc_now(),
            ),
            "supplier approval",
            code,
        )  # fmt: skip
    return get_approval(store, code)


def get_approval(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT a.*, s.code AS supplier_code FROM supplier_approvals a "
        "JOIN suppliers s ON s.id = a.supplier_id WHERE a.code = ?",
        code,
        "supplier approval",
        "approval code",
    )


def set_approval_status(
    store: Store, actor: str | None, code: str, status: str, reason: str = ""
) -> dict[str, Any]:
    status = specs.check_member(status, specs.APPROVAL_STATUSES, "approval status")
    with store.audited(actor, "approval_status", "supplier_approval", code) as entry:
        approval = get_approval(store, code)
        if approval["status"] == status:
            raise ConflictError(f"approval {approval['code']} is already {status}")
        entry.code = approval["code"]
        entry.detail = f"{approval['status']} -> {status}"
        store.conn.execute(
            "UPDATE supplier_approvals SET status = ?, "
            "reason = CASE WHEN ? != '' THEN ? ELSE reason END WHERE id = ?",
            (status, reason.strip(), reason.strip(), approval["id"]),
        )
    return get_approval(store, code)


def approved_suppliers(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    """The approved list as of a date, expiry judged on the day."""
    day = as_of_date(as_of)
    rows = store.rows(
        "SELECT a.*, s.code AS supplier_code, s.name AS supplier_name "
        "FROM supplier_approvals a JOIN suppliers s ON s.id = a.supplier_id "
        "ORDER BY s.code, a.scope"
    )
    for row in rows:
        row["expired"] = bool(
            row["expires_on"] and parse_date(row["expires_on"], "expires on") < day
        )
        row["effective_status"] = "expired" if row["expired"] else row["status"]
    return rows


def require_approved_supplier(
    store: Store, supplier_code: str, kinds: list[str], as_of: str | None = None
) -> None:
    """The purchase-order gate. No approval records: not yet adopted,
    orders flow. With records, every ordered kind needs a live
    approved or conditional record for that kind or for all."""
    supplier = suppliers.get_supplier(store, supplier_code)
    records = store.rows(
        "SELECT * FROM supplier_approvals WHERE supplier_id = ?", (supplier["id"],)
    )
    if not records:
        return
    day = as_of_date(as_of)
    live = [
        r
        for r in records
        if r["status"] in ("approved", "conditional")
        and not (r["expires_on"] and parse_date(r["expires_on"], "expires on") < day)
    ]
    for kind in kinds:
        if not any(r["scope"] in ("all", kind) for r in live):
            raise ConflictError(
                f"supplier {supplier['code']} is not approved for {kind}; "
                "purchase order blocked by the approved supplier list"
            )
