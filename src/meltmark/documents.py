"""Document control: controlled documents with revisions and
approvals, work instructions linked to route steps and parts, and a
usage audit that refuses obsolete revisions.

One approved revision of a document number is current. Approving a
new revision obsoletes the previous approved one in the same
transaction, so the floor can never be pointed at two currents."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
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


def get_document(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM controlled_documents WHERE code = ?",
        code,
        "controlled document",
        "document code",
    )
    row["approvals"] = store.rows(
        "SELECT * FROM document_approvals WHERE document_id = ? ORDER BY decided_on, id",
        (row["id"],),
    )
    row["links"] = store.rows(
        "SELECT * FROM document_links WHERE document_id = ? ORDER BY link_kind, link_ref",
        (row["id"],),
    )
    return row


def list_documents(
    store: Store, kind: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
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
