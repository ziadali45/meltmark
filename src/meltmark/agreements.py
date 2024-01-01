"""Customer quality agreements: signed quality terms per customer and
part, with measurable clauses and periodic reviews. An agreement starts
as a draft, gains clauses (a ppm ceiling, response and containment
hours, certification and traceability duties), and activates only with
at least one clause. Reviews judge measured ppm against the ppm
clause; only an active agreement covering the day covers a shipment."""

from typing import Any

from meltmark import customers, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date

_SELECT = (
    "SELECT a.*, c.code AS customer_code FROM quality_agreements a "
    "JOIN customers c ON c.id = a.customer_id"
)


def create_agreement(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    title: str,
    effective_from: str,
    effective_to: str | None = None,
    part_number: str = "",
    review_due_on: str | None = None,
    owner: str = "",
) -> dict[str, Any]:
    """Draft an agreement. The window must not end before it starts,
    and a review date before the start is refused rather than stored
    as a trap for the report."""
    code = clean_code(code, "agreement code")
    title = clean_text(title, "title")
    start = parse_date(effective_from, "effective from")
    end = parse_date(effective_to, "effective to") if effective_to else None
    if end is not None and end < start:
        raise ValidationError(f"effective to {end} is before effective from {start}")
    review_due = parse_date(review_due_on, "review due on") if review_due_on else None
    if review_due is not None and review_due < start:
        raise ValidationError(f"review due {review_due} is before effective from {start}")
    with store.audited(actor, "create", "quality_agreement", code) as entry:
        customer = customers.get_customer(store, customer_code)
        entry.detail = f"customer={customer['code']} from={start}"
        store.insert_unique(
            "INSERT INTO quality_agreements (code, customer_id, part_number, title, "
            "effective_from, effective_to, review_due_on, owner, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                customer["id"],
                part_number.strip(),
                title,
                start.isoformat(),
                end.isoformat() if end else None,
                review_due.isoformat() if review_due else None,
                owner.strip(),
                entry.actor,
                utc_now(),
            ),
            "quality agreement",
            code,
        )
    return get_agreement(store, code)


def get_agreement(store: Store, code: str) -> dict[str, Any]:
    """One agreement with its clauses and reviews, oldest first."""
    row = store.by_code(_SELECT + " WHERE a.code = ?", code, "quality agreement")
    row["clauses"] = store.rows(
        "SELECT * FROM agreement_clauses WHERE agreement_id = ? ORDER BY clause_kind",
        (row["id"],),
    )
    row["reviews"] = store.rows(
        "SELECT * FROM agreement_reviews WHERE agreement_id = ? ORDER BY reviewed_on, code",
        (row["id"],),
    )
    return row


def list_agreements(
    store: Store, customer_code: str | None = None, status: str | None = None
) -> Rows:
    """Agreements with clause and review counts in one grouped query."""
    wanted = specs.check_member(status, specs.AGREEMENT_STATUSES, "status") if status else None
    return store.filtered(
        _SELECT.replace(
            "a.*",
            "a.*, COUNT(DISTINCT cl.id) AS clause_count, COUNT(DISTINCT rv.id) AS review_count",
        )
        + " LEFT JOIN agreement_clauses cl ON cl.agreement_id = a.id"
        + " LEFT JOIN agreement_reviews rv ON rv.agreement_id = a.id",
        [("c.code = ?", customer_code), ("a.status = ?", wanted)],
        "a.effective_from, a.code",
        group_by="a.id",
    )


def add_clause(
    store: Store,
    actor: str | None,
    code: str,
    agreement_code: str,
    clause_kind: str,
    limit_value: int | None = None,
    description: str = "",
) -> dict[str, Any]:
    """Add one clause to a draft agreement. Measurable kinds require a
    non-negative limit; duty kinds refuse one, so a limit never sits
    on a clause no review can judge. One clause per kind."""
    code = clean_code(code, "clause code")
    kind = specs.check_member(clause_kind, specs.CLAUSE_KINDS, "clause kind")
    if kind in specs.MEASURABLE_CLAUSES:
        if limit_value is None or limit_value < 0:
            raise ValidationError(f"{kind} clause needs a limit of 0 or more")
    elif limit_value is not None:
        raise ValidationError(f"{kind} clause takes no numeric limit")
    with store.audited(actor, "add_clause", "quality_agreement", agreement_code) as entry:
        agreement = get_agreement(store, agreement_code)
        entry.code = agreement["code"]
        entry.detail = f"clause={kind} limit={limit_value}"
        if agreement["status"] != "draft":
            raise ConflictError(
                f"agreement {agreement['code']} is {agreement['status']}; "
                "clauses change only in draft"
            )
        if any(clause["clause_kind"] == kind for clause in agreement["clauses"]):
            raise ConflictError(f"agreement {agreement['code']} already has a {kind} clause")
        store.insert_unique(
            "INSERT INTO agreement_clauses (code, agreement_id, clause_kind, "
            "limit_value, description, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                agreement["id"],
                kind,
                limit_value,
                description.strip(),
                entry.actor,
                utc_now(),
            ),
            "agreement clause",
            code,
        )
    return get_agreement(store, agreement_code)
