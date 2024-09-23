"""Document control: controlled documents with revisions and
approvals, work instructions linked to route steps and parts, and a
usage audit that refuses obsolete revisions.

One approved revision of a document number is current. Approving a
new revision obsoletes the previous approved one in the same
transaction, so the floor can never be pointed at two currents."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, parse_date


def create_document(
    store: Store,
    actor: str | None,
    code: str,
    document_number: str,
    revision: str,
    title: str,
    kind: str,
    owner: str = "",
    review_due_on: str | None = None,
) -> dict[str, Any]:
    """Draft a new revision of a controlled document."""
    code = clean_code(code, "document code")
    number = clean_text(document_number, "document number").upper()
    revision = clean_text(revision, "revision").upper()
    title = clean_text(title, "document title")
    kind = specs.check_member(kind, specs.DOCUMENT_KINDS, "document kind")
    review = parse_date(review_due_on, "review due on").isoformat() if review_due_on else None
    with store.audited(actor, "create", "controlled_document", code) as entry:
        entry.detail = f"{number} rev {revision} {kind}"
        store.insert_unique(
            "INSERT INTO controlled_documents (code, document_number, revision, title, "
            "kind, owner, review_due_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (code, number, revision, title, kind, owner.strip(), review, entry.actor, utc_now()),
            "controlled document",
            code,
        )
    return get_document(store, code)


def _attach_children(store: Store, rows: Rows) -> Rows:
    """Attach approvals and links to document rows with two batched
    fetches, however many documents are being listed."""
    if not rows:
        return rows
    ids = [row["id"] for row in rows]
    approvals = store.in_rows(
        "SELECT * FROM document_approvals WHERE document_id IN "
        "(SELECT value FROM json_each(?)) ORDER BY decided_on, id",
        ids,
    )
    links = store.in_rows(
        "SELECT * FROM document_links WHERE document_id IN "
        "(SELECT value FROM json_each(?)) ORDER BY link_kind, link_ref",
        ids,
    )
    by_document: dict[int, dict[str, list[dict[str, Any]]]] = {
        int(row["id"]): {"approvals": [], "links": []} for row in rows
    }
    for approval in approvals:
        by_document[int(approval["document_id"])]["approvals"].append(approval)
    for link in links:
        by_document[int(link["document_id"])]["links"].append(link)
    for row in rows:
        row.update(by_document[int(row["id"])])
    return rows


def get_document(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM controlled_documents WHERE code = ?",
        code,
        "controlled document",
        "document code",
    )
    return _attach_children(store, [row])[0]


def list_documents(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    return store.filtered(
        "SELECT * FROM controlled_documents",
        [
            specs.member_filter("kind = ?", kind, specs.DOCUMENT_KINDS, "document kind"),
            specs.member_filter("status = ?", status, specs.DOCUMENT_STATUSES, "status"),
        ],
        "document_number, revision",
    )


def current_document(store: Store, document_number: str) -> dict[str, Any] | None:
    """The approved revision in force for a document number, if any."""
    row = store.one(
        "SELECT code FROM controlled_documents WHERE document_number = ? "
        "AND status = 'approved' ORDER BY effective_from DESC, id DESC LIMIT 1",
        (document_number.strip().upper(),),
    )
    return get_document(store, row["code"]) if row else None


def approve_document(
    store: Store,
    actor: str | None,
    code: str,
    approver: str,
    approval_code: str,
    decision: str = "approved",
    decided_on: str | None = None,
    notes: str = "",
    review_due_on: str | None = None,
) -> dict[str, Any]:
    """Approve or reject a draft revision. The approver may not be
    the document owner. Approval obsoletes the previous approved
    revision of the same number and sets effectivity."""
    decision = specs.check_member(decision, specs.APPROVAL_DECISIONS, "decision")
    approver = clean_text(approver, "approver")
    day = date_or_today(decided_on, "decided on")
    review = parse_date(review_due_on, "review due on").isoformat() if review_due_on else None
    with store.audited(actor, "approve_document", "controlled_document", code) as entry:
        document = get_document(store, code)
        if document["status"] != "draft":
            raise ConflictError(f"document {document['code']} is {document['status']}, not draft")
        if document["owner"] and approver.lower() == document["owner"].lower():
            raise ConflictError("the document owner cannot approve their own document")
        entry.code = document["code"]
        entry.detail = f"{decision} by {approver}"
        store.insert_unique(
            "INSERT INTO document_approvals (code, document_id, approver, decision, "
            "decided_on, notes, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                clean_code(approval_code, "approval code"), document["id"], approver,
                decision, day, notes.strip(), entry.actor, utc_now(),
            ),
            "document approval",
            approval_code,
        )  # fmt: skip
        if decision == "approved":
            store.conn.execute(
                "UPDATE controlled_documents SET status = 'obsolete' "
                "WHERE document_number = ? AND status = 'approved' AND id != ?",
                (document["document_number"], document["id"]),
            )
            store.conn.execute(
                "UPDATE controlled_documents SET status = 'approved', effective_from = ?, "
                "review_due_on = COALESCE(?, review_due_on) WHERE id = ?",
                (day, review, document["id"]),
            )
    return get_document(store, code)


def link_document(
    store: Store, actor: str | None, code: str, document_code: str, link_kind: str, link_ref: str
) -> dict[str, Any]:
    """Link a document to a route step, part or operation so the
    current instruction can be found from the work itself."""
    code = clean_code(code, "link code")
    link_kind = specs.check_member(link_kind, specs.DOCUMENT_LINK_KINDS, "link kind")
    ref = clean_text(link_ref, "link reference")
    if link_kind == "route_step":
        ref = specs.check_member(ref, specs.ROUTE_STEPS, "route step")
    elif link_kind == "operation":
        ref = specs.check_member(ref, specs.OPERATIONS, "operation")
    with store.audited(actor, "link_document", "controlled_document", document_code) as entry:
        document = get_document(store, document_code)
        entry.code = document["code"]
        entry.detail = f"{link_kind}={ref}"
        store.insert_unique(
            "INSERT INTO document_links (code, document_id, link_kind, link_ref, actor, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (code, document["id"], link_kind, ref, entry.actor, utc_now()),
            "document link",
            code,
        )
    return get_document(store, document_code)


def documents_for(store: Store, link_kind: str, link_ref: str, current_only: bool = True) -> Rows:
    """Documents linked to a step/part/operation; by default only
    the approved current revisions the floor should be using."""
    link_kind = specs.check_member(link_kind, specs.DOCUMENT_LINK_KINDS, "link kind")
    rows = store.rows(
        "SELECT d.* FROM controlled_documents d "
        "JOIN document_links l ON l.document_id = d.id "
        "WHERE l.link_kind = ? AND l.link_ref = ? "
        "AND (? = 0 OR d.status = 'approved') ORDER BY d.document_number",
        (link_kind, link_ref.strip(), 1 if current_only else 0),
    )
    return _attach_children(store, rows)


def withdraw_document(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Withdraw a document revision: obsolete, unusable, kept for
    history. Withdrawing the current revision leaves the number
    with no current revision until a successor is approved."""
    with store.audited(actor, "withdraw_document", "controlled_document", code) as entry:
        document = get_document(store, code)
        if document["status"] == "obsolete":
            raise ConflictError(f"document {document['code']} is already obsolete")
        entry.code = document["code"]
        entry.detail = f"{document['document_number']} rev {document['revision']} withdrawn"
        store.conn.execute(
            "UPDATE controlled_documents SET status = 'obsolete' WHERE id = ?",
            (document["id"],),
        )
    return get_document(store, code)


def record_usage(
    store: Store,
    actor: str | None,
    code: str,
    document_code: str,
    used_by: str,
    context: str = "",
    used_on: str | None = None,
) -> dict[str, Any]:
    """Record that a document revision was used. Only the approved
    current revision may be used; obsolete and draft revisions are
    refused so usage of a dead instruction is impossible to record
    as legitimate."""
    code = clean_code(code, "usage code")
    used_by = clean_text(used_by, "used by")
    day = date_or_today(used_on, "used on")
    with store.audited(actor, "document_usage", "controlled_document", document_code) as entry:
        document = get_document(store, document_code)
        if document["status"] != "approved":
            raise ConflictError(
                f"document {document['code']} is {document['status']}; "
                "only the approved current revision may be used"
            )
        entry.code = document["code"]
        entry.detail = f"used by {used_by}"
        store.insert_unique(
            "INSERT INTO document_usage (code, document_id, used_by, used_on, context, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, document["id"], used_by, day, context.strip(), entry.actor, utc_now()),
            "document usage",
            code,
        )
    return store.by_code(
        "SELECT u.*, d.code AS document_code, d.document_number, d.revision "
        "FROM document_usage u JOIN controlled_documents d ON d.id = u.document_id "
        "WHERE u.code = ?",
        code,
        "document usage",
        "usage code",
    )


def document_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Review picture: approved documents past or near review date,
    document numbers with no current revision, drafts waiting, and
    usage counts per current document."""
    from meltmark.units import as_of_date

    day = as_of_date(as_of)
    documents = list_documents(store)
    review_overdue, review_due_soon = [], []
    for document in documents:
        if document["status"] != "approved" or not document["review_due_on"]:
            continue
        due = parse_date(document["review_due_on"], "review due on")
        if due < day:
            review_overdue.append(document["code"])
        elif (due - day).days <= 30:
            review_due_soon.append(document["code"])
    numbers = {d["document_number"] for d in documents}
    current_numbers = {d["document_number"] for d in documents if d["status"] == "approved"}
    usage = store.rows(
        "SELECT d.code AS document_code, COUNT(u.id) AS uses, "
        "MAX(u.used_on) AS last_used_on FROM controlled_documents d "
        "LEFT JOIN document_usage u ON u.document_id = d.id "
        "WHERE d.status = 'approved' GROUP BY d.id ORDER BY d.code"
    )
    return {
        "as_of": day.isoformat(),
        "documents_total": len(documents),
        "approved": [d["code"] for d in documents if d["status"] == "approved"],
        "drafts_waiting": [d["code"] for d in documents if d["status"] == "draft"],
        "obsolete": [d["code"] for d in documents if d["status"] == "obsolete"],
        "review_overdue": review_overdue,
        "review_due_soon": review_due_soon,
        "numbers_without_current": sorted(numbers - current_numbers),
        "usage_by_document": usage,
    }
