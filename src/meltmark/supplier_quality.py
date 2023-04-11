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
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, parse_date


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


def open_corrective_action(
    store: Store,
    actor: str | None,
    code: str,
    supplier_code: str,
    title: str,
    issue: str,
    owner: str = "",
    due_on: str | None = None,
    opened_on: str | None = None,
) -> dict[str, Any]:
    """Open an 8D-style corrective action against a supplier."""
    code = clean_code(code, "corrective action code")
    title = clean_text(title, "corrective action title")
    issue = clean_text(issue, "issue")
    due = parse_date(due_on, "due on").isoformat() if due_on else None
    with store.audited(actor, "corrective_open", "supplier", supplier_code) as entry:
        supplier = suppliers.get_supplier(store, supplier_code)
        entry.code = supplier["code"]
        entry.detail = title
        store.insert_unique(
            "INSERT INTO supplier_corrective_actions (code, supplier_id, title, issue, "
            "opened_on, due_on, owner, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, supplier["id"], title, issue,
                date_or_today(opened_on, "opened on"), due, owner.strip(),
                entry.actor, utc_now(),
            ),
            "corrective action",
            code,
        )  # fmt: skip
    return get_corrective_action(store, code)


def get_corrective_action(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT c.*, s.code AS supplier_code FROM supplier_corrective_actions c "
        "JOIN suppliers s ON s.id = c.supplier_id WHERE c.code = ?",
        code,
        "corrective action",
        "corrective action code",
    )
    row["allowed_transitions"] = list(specs.CORRECTIVE_TRANSITIONS[row["status"]])
    return row


def advance_corrective_action(
    store: Store,
    actor: str | None,
    code: str,
    target: str,
    note: str = "",
    on: str | None = None,
) -> dict[str, Any]:
    """Walk the 8D spine. Each step records its evidence in its own
    field: containment, root cause, action, verification. Closing
    from open is the no-action-needed path and needs the note."""
    target = specs.check_member(target, specs.CORRECTIVE_STATUSES, "status")
    field = {
        "containment": "containment",
        "root_cause": "root_cause",
        "action": "action",
        "verification": "verification",
    }.get(target)
    with store.audited(actor, "corrective_advance", "corrective_action", code) as entry:
        action = get_corrective_action(store, code)
        specs.check_transition(
            "corrective action", action["code"], action["status"], target,
            specs.CORRECTIVE_TRANSITIONS,
        )  # fmt: skip
        if field and not note.strip():
            raise ValidationError(f"moving to {target} needs its evidence recorded")
        if target == "closed" and action["status"] == "open" and not note.strip():
            raise ValidationError("closing without action needs the reason recorded")
        entry.code = action["code"]
        entry.detail = f"{action['status']} -> {target}"
        day = date_or_today(on, "on")
        if field:
            store.conn.execute(
                f"UPDATE supplier_corrective_actions SET status = ?, {field} = ? WHERE id = ?",
                (target, note.strip(), action["id"]),
            )
        elif target == "closed":
            store.conn.execute(
                "UPDATE supplier_corrective_actions SET status = 'closed', closed_on = ?, "
                "verification = CASE WHEN verification = '' THEN ? ELSE verification END "
                "WHERE id = ?",
                (day, note.strip(), action["id"]),
            )
    return get_corrective_action(store, code)


def list_corrective_actions(
    store: Store, supplier_code: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT c.*, s.code AS supplier_code FROM supplier_corrective_actions c "
        "JOIN suppliers s ON s.id = c.supplier_id",
        [
            ("s.code = ?", clean_code(supplier_code, "supplier code") if supplier_code else None),
            specs.member_filter("c.status = ?", status, specs.CORRECTIVE_STATUSES, "status"),
        ],
        "c.opened_on, c.code",
    )
    for row in rows:
        row["allowed_transitions"] = list(specs.CORRECTIVE_TRANSITIONS[row["status"]])
    return rows


def supplier_scorecard(
    store: Store, supplier_code: str, as_of: str | None = None
) -> dict[str, Any]:
    """Delivery, quality and price from recorded history, in bp.

    Delivery: receipts on or before the line delivery date (lines
    without a date are excluded, not assumed on time). Quality:
    receipts carrying a certificate, blended with the latest audit
    score when one exists. Price: this supplier's average unit cost
    against the cheapest average for the same kinds across suppliers
    (10000 bp at or below the cheapest). Overall is the mean of the
    parts that have evidence; missing evidence is named, not faked."""
    supplier = suppliers.get_supplier(store, supplier_code)
    delivery = store.aggregate(
        "SELECT COUNT(*) AS receipts, "
        "SUM(CASE WHEN substr(gr.received_at, 1, 10) <= l.delivery_date THEN 1 ELSE 0 END) "
        "AS on_time FROM goods_receipts gr JOIN po_lines l ON l.id = gr.po_line_id "
        "JOIN purchase_orders po ON po.id = l.po_id "
        "WHERE po.supplier_id = ? AND l.delivery_date IS NOT NULL",
        (supplier["id"],),
    )
    quality = store.aggregate(
        "SELECT COUNT(*) AS receipts, "
        "SUM(CASE WHEN gr.cert_ref != '' THEN 1 ELSE 0 END) AS certified "
        "FROM goods_receipts gr JOIN po_lines l ON l.id = gr.po_line_id "
        "JOIN purchase_orders po ON po.id = l.po_id WHERE po.supplier_id = ?",
        (supplier["id"],),
    )
    prices = store.rows(
        "SELECT l.kind, AVG(l.unit_cost_cents_per_kg) AS avg_cost, "
        "(SELECT MIN(avg2) FROM (SELECT AVG(l2.unit_cost_cents_per_kg) AS avg2 "
        "FROM po_lines l2 JOIN purchase_orders po2 ON po2.id = l2.po_id "
        "WHERE l2.kind = l.kind AND l2.unit_cost_cents_per_kg > 0 "
        "GROUP BY po2.supplier_id)) AS cheapest "
        "FROM po_lines l JOIN purchase_orders po ON po.id = l.po_id "
        "WHERE po.supplier_id = ? AND l.unit_cost_cents_per_kg > 0 GROUP BY l.kind",
        (supplier["id"],),
    )
    delivery_bp = (
        int(delivery["on_time"] or 0) * 10_000 // int(delivery["receipts"])
        if delivery["receipts"]
        else None
    )
    cert_bp = (
        int(quality["certified"] or 0) * 10_000 // int(quality["receipts"])
        if quality["receipts"]
        else None
    )
    audit = latest_audit(store, int(supplier["id"]))
    quality_parts = [
        p for p in (cert_bp, int(audit["score_bp"]) if audit else None) if p is not None
    ]
    quality_bp = sum(quality_parts) // len(quality_parts) if quality_parts else None
    price_scores = [
        min(10_000, int(float(row["cheapest"]) * 10_000 / float(row["avg_cost"])))
        for row in prices
        if row["avg_cost"]
    ]
    price_bp = sum(price_scores) // len(price_scores) if price_scores else None
    parts = {"delivery_bp": delivery_bp, "quality_bp": quality_bp, "price_bp": price_bp}
    present = [value for value in parts.values() if value is not None]
    open_actions = store.aggregate(
        "SELECT COUNT(*) AS n FROM supplier_corrective_actions "
        "WHERE supplier_id = ? AND status != 'closed'",
        (supplier["id"],),
    )["n"]
    return {
        "supplier_code": supplier["code"],
        "as_of": as_of_date(as_of).isoformat(),
        **parts,
        "overall_bp": sum(present) // len(present) if present else None,
        "evidence": {
            "dated_receipts": int(delivery["receipts"]),
            "receipts": int(quality["receipts"]),
            "latest_audit": audit["code"] if audit else None,
            "priced_kinds": [row["kind"] for row in prices],
        },
        "missing_evidence": [name for name, value in parts.items() if value is None],
        "open_corrective_actions": int(open_actions),
    }


def supplier_quality_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Approved list standing, audits due, open corrective actions
    (overdue named), and a scorecard per supplier."""
    day = as_of_date(as_of)
    approvals = approved_suppliers(store, day.isoformat())
    audits_due = [
        a["code"]
        for a in list_audits(store)
        if a["next_due_on"] and parse_date(a["next_due_on"], "next due on") < day
    ]
    open_actions = [a for a in list_corrective_actions(store) if a["status"] != "closed"]
    overdue_actions = [
        a["code"] for a in open_actions if a["due_on"] and parse_date(a["due_on"], "due on") < day
    ]
    return {
        "as_of": day.isoformat(),
        "approved": [a["supplier_code"] for a in approvals if a["effective_status"] == "approved"],
        "conditional": [
            a["supplier_code"] for a in approvals if a["effective_status"] == "conditional"
        ],
        "suspended_or_expired": [
            a["supplier_code"]
            for a in approvals
            if a["effective_status"] in ("suspended", "expired", "removed")
        ],
        "audits_overdue": audits_due,
        "corrective_actions_open": [a["code"] for a in open_actions],
        "corrective_actions_overdue": overdue_actions,
        "scorecards": [
            supplier_scorecard(store, s["code"], day.isoformat())
            for s in suppliers.list_suppliers(store)
        ],
    }
