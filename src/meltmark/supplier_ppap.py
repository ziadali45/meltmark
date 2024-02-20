"""Supplier PPAP linkage: which suppliers owe PPAP evidence for the
materials and processes feeding a part, and whether it is approved.

A link ties a supplier (and scope) to a customer PPAP submission or
directly to a part. Approval needs a date; expiry is judged against
the report day, so an approved-but-expired link never reads as cover.
The risk report names suppliers with open purchase orders and no
approved, unexpired link.
"""

from typing import Any

from meltmark import ppap, specs, suppliers
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import as_of_date, clean_code, parse_date

_SELECT = (
    "SELECT l.*, s.code AS supplier_code, p.code AS submission_code "
    "FROM supplier_ppap_links l JOIN suppliers s ON s.id = l.supplier_id "
    "LEFT JOIN ppap_submissions p ON p.id = l.submission_id"
)


def create_link(
    store: Store,
    actor: str | None,
    code: str,
    supplier_code: str,
    scope: str,
    submission_code: str | None = None,
    part_number: str = "",
    due_on: str | None = None,
    reference: str = "",
) -> dict[str, Any]:
    """Require PPAP evidence from a supplier. A submission link
    inherits the submission's part when none is named."""
    code = clean_code(code, "link code")
    scope = specs.check_member(scope, specs.SUPPLIER_PPAP_SCOPES, "scope")
    due = parse_date(due_on, "due on") if due_on else None
    with store.audited(actor, "create", "supplier_ppap_link", code) as entry:
        supplier = suppliers.get_supplier(store, supplier_code)
        submission_id = None
        part = part_number.strip()
        if submission_code:
            submission = ppap.get_submission(store, submission_code)
            submission_id = int(submission["id"])
            part = part or str(submission["part_number"])
        entry.detail = f"supplier={supplier['code']} scope={scope} part={part or '-'}"
        store.insert_unique(
            "INSERT INTO supplier_ppap_links (code, supplier_id, submission_id, "
            "part_number, scope, due_on, reference, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                supplier["id"],
                submission_id,
                part,
                scope,
                due.isoformat() if due else None,
                reference.strip(),
                entry.actor,
                utc_now(),
            ),
            "supplier PPAP link",
            code,
        )
    return get_link(store, code)


def get_link(store: Store, code: str, as_of: str | None = None) -> dict[str, Any]:
    row = store.by_code(_SELECT + " WHERE l.code = ?", code, "supplier PPAP link")
    return _with_state(row, as_of)


def _with_state(row: dict[str, Any], as_of: str | None = None) -> dict[str, Any]:
    day = as_of_date(as_of)
    expires = row["expires_on"]
    row["expired"] = bool(expires and parse_date(expires, "expires on") < day)
    row["covers"] = row["status"] == "approved" and not row["expired"]
    row["overdue"] = bool(
        row["status"] in ("required", "received")
        and row["due_on"]
        and parse_date(row["due_on"], "due on") < day
    )
    return row


def list_links(
    store: Store,
    supplier_code: str | None = None,
    status: str | None = None,
    as_of: str | None = None,
) -> Rows:
    wanted = specs.check_member(status, specs.SUPPLIER_PPAP_STATUSES, "status") if status else None
    rows = store.filtered(
        _SELECT,
        [("s.code = ?", supplier_code), ("l.status = ?", wanted)],
        "l.due_on IS NULL, l.due_on, l.code",
    )
    return [_with_state(row, as_of) for row in rows]


def set_link_status(
    store: Store,
    actor: str | None,
    code: str,
    status: str,
    on: str | None = None,
    expires_on: str | None = None,
) -> dict[str, Any]:
    """Move a link through required -> received -> approved/rejected.
    Approval stamps the approval date and optional expiry."""
    wanted = specs.check_member(status, specs.SUPPLIER_PPAP_STATUSES, "status")
    day = as_of_date(on)
    expires = parse_date(expires_on, "expires on") if expires_on else None
    if expires is not None and expires < day:
        raise ValidationError(f"expires on {expires} is before {day}")
    with store.audited(actor, "set_status", "supplier_ppap_link", code) as entry:
        link = get_link(store, code)
        entry.code = link["code"]
        entry.detail = f"{link['status']}->{wanted}"
        if link["status"] == wanted:
            raise ConflictError(f"link {link['code']} is already {wanted}")
        if wanted == "approved" and link["status"] == "required":
            raise ConflictError(
                f"link {link['code']} is still required; record receipt before approval"
            )
        store.conn.execute(
            "UPDATE supplier_ppap_links SET status = ?, "
            "approved_on = CASE WHEN ? = 'approved' THEN ? ELSE approved_on END, "
            "expires_on = COALESCE(?, expires_on) WHERE id = ?",
            (wanted, wanted, day.isoformat(), expires.isoformat() if expires else None, link["id"]),
        )
    return get_link(store, code)
