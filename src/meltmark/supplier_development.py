"""Supplier development: plans for suppliers worth improving, visits
that record what was seen, improvement projects judged against a
baseline, and a phase-out workflow for suppliers being left. A plan
activates only with an objective; a visit with a negative outcome
surfaces in the report until a later visit improves on it; a
phase-out cannot complete before its last-order date or without a
replacement named or stock cover recorded."""

from typing import Any

from meltmark import specs, suppliers
from meltmark.errors import ConflictError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date


def _supplier_id(store: Store, supplier_code: str) -> int:
    return int(suppliers.get_supplier(store, supplier_code)["id"])


def create_plan(
    store: Store,
    actor: str | None,
    code: str,
    supplier_code: str,
    title: str,
    objective: str = "",
    owner: str = "",
    target_on: str | None = None,
) -> dict[str, Any]:
    target = parse_date(target_on, "target date").isoformat() if target_on else None
    with store.audited(actor, "create", "supplier_development_plan", code) as entry:
        supplier = suppliers.get_supplier(store, supplier_code)
        entry.detail = f"supplier={supplier['code']}"
        store.insert_unique(
            "INSERT INTO supplier_development_plans (code, supplier_id, title, objective, "
            "owner, target_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (clean_code(code, "plan code"), supplier["id"], clean_text(title, "plan title"),
             objective.strip(), owner.strip(), target, entry.actor, utc_now()),
            "supplier development plan",
            code,
        )  # fmt: skip
    return get_plan(store, code)


def get_plan(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT p.*, s.code AS supplier_code FROM supplier_development_plans p "
        "JOIN suppliers s ON s.id = p.supplier_id WHERE p.code = ?",
        code, "supplier development plan", "plan code",
    )  # fmt: skip
    counts = store.aggregate(
        "SELECT COUNT(*) AS total, SUM(status = 'completed') AS done "
        "FROM supplier_improvement_projects WHERE plan_id = ?",
        (row["id"],),
    )
    row["projects_total"] = int(counts["total"])
    row["projects_completed"] = int(counts["done"] or 0)
    return row


def list_plans(store: Store, supplier_code: str | None = None, status: str | None = None) -> Rows:
    """Plans with project counts from one grouped join, not a re-fetch
    per plan through get_plan."""
    supplier_id = _supplier_id(store, supplier_code) if supplier_code else None
    rows = store.filtered(
        "SELECT p.*, s.code AS supplier_code, "
        "COUNT(pr.id) AS projects_total, "
        "COALESCE(SUM(pr.status = 'completed'), 0) AS projects_completed "
        "FROM supplier_development_plans p "
        "JOIN suppliers s ON s.id = p.supplier_id "
        "LEFT JOIN supplier_improvement_projects pr ON pr.plan_id = p.id",
        [
            ("p.supplier_id = ?", supplier_id),
            specs.member_filter("p.status = ?", status, specs.DEVELOPMENT_PLAN_STATUSES, "status"),
        ],
        "p.target_on IS NULL, p.target_on, p.code",
        group_by="p.id",
    )
    for row in rows:
        row["projects_total"] = int(row["projects_total"])
        row["projects_completed"] = int(row["projects_completed"])
    return rows


def set_plan_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    wanted = specs.check_member(status, specs.DEVELOPMENT_PLAN_STATUSES, "plan status")
    with store.audited(actor, "set_status", "supplier_development_plan", code) as entry:
        row = get_plan(store, code)
        entry.code = row["code"]
        entry.detail = f"status={wanted} supplier={row['supplier_code']}"
        if row["status"] in ("completed", "cancelled"):
            raise ConflictError(f"development plan {row['code']} is {row['status']}")
        if wanted == "active" and not row["objective"]:
            raise ConflictError(f"development plan {row['code']} has no objective to activate")
        if wanted == "completed" and row["projects_total"] > row["projects_completed"]:
            open_count = row["projects_total"] - row["projects_completed"]
            raise ConflictError(
                f"development plan {row['code']} has {open_count} unfinished projects"
            )
        started = "COALESCE(started_on, date('now'))" if wanted == "active" else "started_on"
        store.conn.execute(
            f"UPDATE supplier_development_plans SET status = ?, started_on = {started} "
            "WHERE id = ?",
            (wanted, row["id"]),
        )
    return get_plan(store, code)


def record_visit(
    store: Store,
    actor: str | None,
    code: str,
    supplier_code: str,
    visited_on: str,
    visitor: str,
    purpose: str,
    outcome: str,
    findings: str = "",
    next_visit_on: str | None = None,
) -> dict[str, Any]:
    wanted_purpose = specs.check_member(purpose, specs.VISIT_PURPOSES, "visit purpose")
    wanted_outcome = specs.check_member(outcome, specs.VISIT_OUTCOMES, "visit outcome")
    day = parse_date(visited_on, "visit date").isoformat()
    following = parse_date(next_visit_on, "next visit date").isoformat() if next_visit_on else None
    if following and following <= day:
        raise ConflictError("next visit must be after this visit")
    with store.audited(actor, "create", "supplier_visit", code) as entry:
        supplier = suppliers.get_supplier(store, supplier_code)
        entry.detail = (
            f"supplier={supplier['code']} purpose={wanted_purpose} outcome={wanted_outcome}"
        )
        store.insert_audited_row(
            entry,
            "supplier_visits",
            {
                "code": clean_code(code, "visit code"),
                "supplier_id": supplier["id"],
                "visited_on": day,
                "visitor": clean_text(visitor, "visitor"),
                "purpose": wanted_purpose,
                "outcome": wanted_outcome,
                "findings": findings.strip(),
                "next_visit_on": following,
            },
            "supplier visit",
            code,
        )
    return get_visit(store, code)


def get_visit(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT v.*, s.code AS supplier_code FROM supplier_visits v "
        "JOIN suppliers s ON s.id = v.supplier_id WHERE v.code = ?",
        code, "supplier visit", "visit code",
    )  # fmt: skip


def list_visits(store: Store, supplier_code: str | None = None, outcome: str | None = None) -> Rows:
    supplier_id = _supplier_id(store, supplier_code) if supplier_code else None
    return store.filtered(
        "SELECT v.*, s.code AS supplier_code FROM supplier_visits v "
        "JOIN suppliers s ON s.id = v.supplier_id",
        [
            ("v.supplier_id = ?", supplier_id),
            specs.member_filter("v.outcome = ?", outcome, specs.VISIT_OUTCOMES, "outcome"),
        ],
        "v.visited_on DESC, v.code",
    )


def add_project(
    store: Store,
    actor: str | None,
    code: str,
    supplier_code: str,
    title: str,
    plan_code: str | None = None,
    baseline: str = "",
    target: str = "",
    owner: str = "",
    due_on: str | None = None,
) -> dict[str, Any]:
    due = parse_date(due_on, "due date").isoformat() if due_on else None
    with store.audited(actor, "create", "supplier_improvement_project", code) as entry:
        supplier = suppliers.get_supplier(store, supplier_code)
        plan_id = get_plan(store, plan_code)["id"] if plan_code else None
        entry.detail = f"supplier={supplier['code']} plan={plan_code or '-'}"
        store.insert_audited_row(
            entry,
            "supplier_improvement_projects",
            {
                "code": clean_code(code, "project code"),
                "supplier_id": supplier["id"],
                "plan_id": plan_id,
                "title": clean_text(title, "project title"),
                "baseline": baseline.strip(),
                "target": target.strip(),
                "owner": owner.strip(),
                "due_on": due,
            },
            "supplier improvement project",
            code,
        )
    return get_project(store, code)


def get_project(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT p.*, s.code AS supplier_code, d.code AS plan_code "
        "FROM supplier_improvement_projects p "
        "JOIN suppliers s ON s.id = p.supplier_id "
        "LEFT JOIN supplier_development_plans d ON d.id = p.plan_id WHERE p.code = ?",
        code, "supplier improvement project", "project code",
    )  # fmt: skip


def set_project_status(
    store: Store,
    actor: str | None,
    code: str,
    status: str,
    result: str = "",
    completed_on: str | None = None,
) -> dict[str, Any]:
    wanted = specs.check_member(status, specs.IMPROVEMENT_STATUSES, "project status")
    day = parse_date(completed_on, "completed date").isoformat() if completed_on else None
    with store.audited(actor, "set_status", "supplier_improvement_project", code) as entry:
        row = get_project(store, code)
        entry.code = row["code"]
        entry.detail = f"status={wanted} supplier={row['supplier_code']}"
        if row["status"] in ("completed", "cancelled"):
            raise ConflictError(f"improvement project {row['code']} is {row['status']}")
        if wanted == "completed" and not result.strip():
            raise ConflictError("completing an improvement project needs its result")
        store.conn.execute(
            "UPDATE supplier_improvement_projects SET status = ?, result = ?, "
            "completed_on = CASE WHEN ? = 'completed' "
            "THEN COALESCE(?, date('now')) ELSE completed_on END WHERE id = ?",
            (wanted, result.strip() or row["result"], wanted, day, row["id"]),
        )
    return get_project(store, code)


def list_projects(
    store: Store, supplier_code: str | None = None, status: str | None = None
) -> Rows:
    supplier_id = _supplier_id(store, supplier_code) if supplier_code else None
    return store.filtered(
        "SELECT p.*, s.code AS supplier_code, d.code AS plan_code "
        "FROM supplier_improvement_projects p "
        "JOIN suppliers s ON s.id = p.supplier_id "
        "LEFT JOIN supplier_development_plans d ON d.id = p.plan_id",
        [
            ("p.supplier_id = ?", supplier_id),
            specs.member_filter("p.status = ?", status, specs.IMPROVEMENT_STATUSES, "status"),
        ],
        "p.due_on IS NULL, p.due_on, p.code",
    )


def start_phase_out(
    store: Store,
    actor: str | None,
    code: str,
    supplier_code: str,
    reason: str,
    notice_on: str | None = None,
    last_order_on: str | None = None,
    replacement_supplier_code: str = "",
    stock_cover_days: int | None = None,
    notes: str = "",
) -> dict[str, Any]:
    wanted_reason = specs.check_member(reason, specs.PHASE_OUT_REASONS, "phase-out reason")
    notice = parse_date(notice_on, "notice date").isoformat() if notice_on else None
    last = parse_date(last_order_on, "last order date").isoformat() if last_order_on else None
    if notice and last and last < notice:
        raise ConflictError("last order date is before the notice date")
    if stock_cover_days is not None and stock_cover_days < 0:
        raise ConflictError("stock cover cannot be negative")
    with store.audited(actor, "create", "supplier_phase_out", code) as entry:
        supplier = suppliers.get_supplier(store, supplier_code)
        replacement = replacement_supplier_code.strip()
        if replacement:
            suppliers.get_supplier(store, replacement)
            if replacement == supplier["code"]:
                raise ConflictError("a supplier cannot be its own replacement")
        entry.detail = f"supplier={supplier['code']} reason={wanted_reason}"
        store.insert_audited_row(
            entry,
            "supplier_phase_outs",
            {
                "code": clean_code(code, "phase-out code"),
                "supplier_id": supplier["id"],
                "reason": wanted_reason,
                "notice_on": notice,
                "last_order_on": last,
                "replacement_supplier_code": replacement,
                "stock_cover_days": stock_cover_days,
                "notes": notes.strip(),
            },
            "supplier phase-out",
            code,
        )
    return get_phase_out(store, code)


def get_phase_out(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT x.*, s.code AS supplier_code FROM supplier_phase_outs x "
        "JOIN suppliers s ON s.id = x.supplier_id WHERE x.code = ?",
        code, "supplier phase-out", "phase-out code",
    )  # fmt: skip


def set_phase_out_status(
    store: Store, actor: str | None, code: str, status: str, as_of: str | None = None
) -> dict[str, Any]:
    wanted = specs.check_member(status, specs.PHASE_OUT_STATUSES, "phase-out status")
    today = parse_date(as_of, "as of").isoformat() if as_of else utc_now()[:10]
    with store.audited(actor, "set_status", "supplier_phase_out", code) as entry:
        row = get_phase_out(store, code)
        entry.code = row["code"]
        entry.detail = f"status={wanted} supplier={row['supplier_code']}"
        if row["status"] in ("completed", "cancelled"):
            raise ConflictError(f"phase-out {row['code']} is {row['status']}")
        if wanted == "completed":
            if row["last_order_on"] and row["last_order_on"] > today:
                raise ConflictError(
                    f"phase-out {row['code']} last order is {row['last_order_on']}; "
                    "it cannot complete before then"
                )
            if not row["replacement_supplier_code"] and not row["stock_cover_days"]:
                raise ConflictError(
                    "completing a phase-out needs a replacement supplier or recorded stock cover"
                )
        store.conn.execute(
            "UPDATE supplier_phase_outs SET status = ? WHERE id = ?", (wanted, row["id"])
        )
    return get_phase_out(store, code)


def development_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    today = parse_date(as_of, "as of").isoformat() if as_of else utc_now()[:10]
    latest_negative = store.rows(
        "SELECT s.code AS supplier_code, v.code AS visit_code, v.visited_on "
        "FROM supplier_visits v JOIN suppliers s ON s.id = v.supplier_id "
        "WHERE v.outcome = 'negative' AND NOT EXISTS ("
        "  SELECT 1 FROM supplier_visits later WHERE later.supplier_id = v.supplier_id "
        "  AND later.visited_on > v.visited_on) ORDER BY v.visited_on, s.code"
    )
    overdue_projects = store.rows(
        "SELECT p.code, s.code AS supplier_code, p.title, p.owner, p.due_on "
        "FROM supplier_improvement_projects p JOIN suppliers s ON s.id = p.supplier_id "
        "WHERE p.status IN ('open', 'in_progress') AND p.due_on IS NOT NULL "
        "AND p.due_on < ? ORDER BY p.due_on, p.code",
        (today,),
    )
    visits_due = store.rows(
        "SELECT v.code, s.code AS supplier_code, v.next_visit_on FROM supplier_visits v "
        "JOIN suppliers s ON s.id = v.supplier_id WHERE v.next_visit_on IS NOT NULL "
        "AND v.next_visit_on < ? AND NOT EXISTS ("
        "  SELECT 1 FROM supplier_visits later WHERE later.supplier_id = v.supplier_id "
        "  AND later.visited_on > v.visited_on) ORDER BY v.next_visit_on, v.code",
        (today,),
    )
    return {
        "as_of": today,
        "active_plans": [p["code"] for p in list_plans(store, status="active")],
        "latest_visit_negative": latest_negative,
        "overdue_projects": overdue_projects,
        "visits_overdue": visits_due,
        "phase_outs_in_progress": store.rows(
            "SELECT x.code, s.code AS supplier_code, x.reason, x.last_order_on "
            "FROM supplier_phase_outs x JOIN suppliers s ON s.id = x.supplier_id "
            "WHERE x.status IN ('planned', 'in_progress') ORDER BY x.code"
        ),
    }
