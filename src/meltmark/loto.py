"""Lockout/tagout procedures: one written procedure per equipment
item, naming every energy source that can move, heat, pressurise
or drop something on the person doing the work.

A procedure stays a draft until each energy source carries an
isolation point, a lock device and a verification step; only then
can it be activated. A passed periodic audit records the review
and sets the next annual due date."""

from datetime import timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, parse_date


def create_procedure(
    store: Store,
    actor: str | None,
    code: str,
    equipment: str,
    area: str = "",
    revision: int = 1,
    notes: str = "",
) -> dict[str, Any]:
    """Open a draft lockout procedure for one equipment item."""
    cleaned = clean_code(code, "procedure code")
    item = clean_text(equipment, "equipment")
    if revision <= 0:
        raise ValidationError(f"revision must be positive, got {revision}")
    store.insert_audited(
        actor,
        "loto_procedure",
        cleaned,
        f"equipment={item} revision={revision}",
        "loto_procedures",
        {
            "code": cleaned,
            "equipment": item,
            "area": area.strip(),
            "revision": revision,
            "status": "draft",
            "notes": notes.strip(),
        },
        "loto procedure",
    )
    return get_procedure(store, cleaned)


def _with_sources(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "loto_energy_sources", "procedure_id", "energy_sources", "id")
    store.attach_children(rows, "loto_audits", "procedure_id", "audits", "audited_on")
    for row in rows:
        sources = row["energy_sources"]
        row["energy_kinds"] = sorted({source["energy_kind"] for source in sources})
        row["incomplete_sources"] = [
            source["code"]
            for source in sources
            if not source["lock_device"] or not source["verification"]
        ]
        row["ready_to_activate"] = bool(sources) and not row["incomplete_sources"]
    return rows


def get_procedure(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM loto_procedures WHERE code = ?", code, "loto procedure", "procedure code"
    )
    return _with_sources(store, [row])[0]


def list_procedures(store: Store, area: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM loto_procedures",
        [
            ("area = ?", area.strip() if area else None),
            specs.member_filter("status = ?", status, specs.LOTO_STATUSES, "status"),
        ],
        "equipment, code",
    )
    return _with_sources(store, rows)


def add_energy_source(
    store: Store,
    actor: str | None,
    code: str,
    procedure_code: str,
    energy_kind: str,
    isolation_point: str,
    lock_device: str = "",
    verification: str = "",
) -> dict[str, Any]:
    """Add one energy source to a draft procedure. The isolation
    point is mandatory now; lock device and verification may be
    completed before activation, which refuses incomplete rows."""
    cleaned = clean_code(code, "energy source code")
    kind = specs.check_member(energy_kind, specs.LOTO_ENERGY_KINDS, "energy kind")
    point = clean_text(isolation_point, "isolation point")
    with store.audited(actor, "add_energy_source", "loto_procedure", procedure_code) as entry:
        procedure = get_procedure(store, procedure_code)
        entry.code = procedure["code"]
        if procedure["status"] != "draft":
            raise ConflictError(
                f"procedure {procedure['code']} is {procedure['status']}; "
                "energy sources change only in draft"
            )
        entry.detail = f"energy={kind} point={point}"
        store.insert_audited_row(
            entry,
            "loto_energy_sources",
            {
                "code": cleaned,
                "procedure_id": procedure["id"],
                "energy_kind": kind,
                "isolation_point": point,
                "lock_device": lock_device.strip(),
                "verification": verification.strip(),
            },
            "loto energy source",
            cleaned,
        )
    return get_procedure(store, procedure_code)


def complete_energy_source(
    store: Store,
    actor: str | None,
    source_code: str,
    lock_device: str,
    verification: str,
) -> dict[str, Any]:
    """Fill in the lock device and verification step a draft energy
    source was missing, so the procedure can be activated."""
    device = clean_text(lock_device, "lock device")
    step = clean_text(verification, "verification")
    with store.audited(actor, "complete_energy_source", "loto_energy_source", source_code) as entry:
        source = store.by_code(
            "SELECT e.*, p.code AS procedure_code, p.status AS procedure_status "
            "FROM loto_energy_sources e JOIN loto_procedures p ON p.id = e.procedure_id "
            "WHERE e.code = ?",
            source_code,
            "loto energy source",
            "energy source code",
        )
        entry.code = source["code"]
        if source["procedure_status"] != "draft":
            raise ConflictError(
                f"procedure {source['procedure_code']} is {source['procedure_status']}; "
                "energy sources change only in draft"
            )
        entry.detail = f"device={device}"
        store.conn.execute(
            "UPDATE loto_energy_sources SET lock_device = ?, verification = ? WHERE id = ?",
            (device, step, source["id"]),
        )
    return get_procedure(store, source["procedure_code"])


def activate_procedure(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Activate a draft procedure once every energy source is fully
    described; an incomplete source names itself in the refusal."""
    with store.audited(actor, "activate", "loto_procedure", code) as entry:
        procedure = get_procedure(store, code)
        entry.code = procedure["code"]
        if procedure["status"] != "draft":
            raise ConflictError(
                f"procedure {procedure['code']} is {procedure['status']}, not draft"
            )
        if not procedure["energy_sources"]:
            raise ConflictError(f"procedure {procedure['code']} names no energy sources")
        if procedure["incomplete_sources"]:
            missing = ", ".join(procedure["incomplete_sources"])
            raise ConflictError(f"energy sources incomplete: {missing}")
        entry.detail = f"sources={len(procedure['energy_sources'])}"
        store.conn.execute(
            "UPDATE loto_procedures SET status = 'active' WHERE id = ?", (procedure["id"],)
        )
    return get_procedure(store, code)


def record_audit(
    store: Store,
    actor: str | None,
    code: str,
    procedure_code: str,
    auditor: str,
    result: str,
    audited_on: str | None = None,
    findings: int = 0,
) -> dict[str, Any]:
    """Record the periodic audit of an active procedure. A pass is
    the annual review: it stamps reviewed_on and the next due date.
    A fail leaves the due date standing so the report keeps it red."""
    cleaned = clean_code(code, "audit code")
    person = clean_text(auditor, "auditor")
    outcome = specs.check_member(result, specs.LOTO_AUDIT_RESULTS, "result")
    if findings < 0:
        raise ValidationError(f"findings must not be negative, got {findings}")
    day = date_or_today(audited_on, "audited on")
    with store.audited(actor, "record_audit", "loto_procedure", procedure_code) as entry:
        procedure = get_procedure(store, procedure_code)
        entry.code = procedure["code"]
        if procedure["status"] != "active":
            raise ConflictError(
                f"procedure {procedure['code']} is {procedure['status']}; "
                "only active procedures are audited"
            )
        entry.detail = f"auditor={person} result={outcome} findings={findings}"
        store.insert_audited_row(
            entry,
            "loto_audits",
            {
                "code": cleaned,
                "procedure_id": procedure["id"],
                "auditor": person,
                "audited_on": day,
                "result": outcome,
                "findings": findings,
            },
            "loto audit",
            cleaned,
        )
        if outcome == "pass":
            due = (parse_date(day, "audited on") + timedelta(days=365)).isoformat()
            store.conn.execute(
                "UPDATE loto_procedures SET reviewed_on = ?, next_review_due_on = ? WHERE id = ?",
                (day, due, procedure["id"]),
            )
    return get_procedure(store, procedure_code)


def loto_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Procedures by status, active procedures never audited, and
    reviews overdue at the as-of date."""
    day = as_of_date(as_of)
    totals = store.aggregate(
        "SELECT COUNT(*) AS procedures, SUM(status = 'active') AS active, "
        "SUM(status = 'draft') AS draft, SUM(status = 'retired') AS retired "
        "FROM loto_procedures"
    )
    never_audited = store.rows(
        "SELECT p.code, p.equipment, p.area FROM loto_procedures p "
        "WHERE p.status = 'active' AND NOT EXISTS "
        "(SELECT 1 FROM loto_audits a WHERE a.procedure_id = p.id) "
        "ORDER BY p.code"
    )
    overdue = store.rows(
        "SELECT code, equipment, area, next_review_due_on FROM loto_procedures "
        "WHERE status = 'active' AND next_review_due_on < ? "
        "ORDER BY next_review_due_on, code",
        (day.isoformat(),),
    )
    return {
        "as_of": day.isoformat(),
        "procedures": int(totals["procedures"]),
        "active": int(totals["active"] or 0),
        "draft": int(totals["draft"] or 0),
        "retired": int(totals["retired"] or 0),
        "never_audited": never_audited,
        "overdue_reviews": overdue,
    }


def retire_procedure(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Retire a procedure when its equipment leaves service. The
    record stays for audit history; it leaves the active report."""
    with store.audited(actor, "retire", "loto_procedure", code) as entry:
        procedure = get_procedure(store, code)
        entry.code = procedure["code"]
        if procedure["status"] == "retired":
            raise ConflictError(f"procedure {procedure['code']} is already retired")
        entry.detail = f"equipment={procedure['equipment']}"
        store.conn.execute(
            "UPDATE loto_procedures SET status = 'retired' WHERE id = ?", (procedure["id"],)
        )
    return get_procedure(store, code)
