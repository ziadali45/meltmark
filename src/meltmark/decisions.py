"""Shared spine for submitted-record decisions: a record submitted
for review is accepted or rejected with a reason, on a stated day.

Material declarations and kaizen suggestions differ in their
decision vocabulary and extra guards, but the decision mechanics
are identical. Table and entity names are the domain module's
internal constants."""

from collections.abc import Callable
from typing import Any

from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from meltmark.units import clean_text, date_or_today


def decide(
    store: Store,
    actor: str | None,
    code: str,
    decision: str,
    reason: str = "",
    decided_on: str | None = None,
    *,
    entity: str,
    table: str,
    label: str,
    accepted: str,
    load: Callable[[Store, str], dict[str, Any]],
    extra_guard: Callable[[dict[str, Any], str], None] | None = None,
) -> dict[str, Any]:
    """Record the decision on one submitted record. Rejection
    needs a reason; only a submitted record is decided."""
    if decision not in (accepted, "rejected"):
        raise ValidationError(f"decision must be {accepted} or rejected, got {decision!r}")
    if decision == "rejected" and not reason.strip():
        raise ValidationError(f"a rejected {label} needs a decision reason")
    day = date_or_today(decided_on, "decided on")
    with store.audited(actor, "decide", entity, code) as entry:
        record = load(store, code)
        entry.code = record["code"]
        if record["status"] != "submitted":
            raise ConflictError(
                f"{label} {record['code']} is {record['status']}; "
                f"only a submitted {label} is decided"
            )
        if extra_guard is not None:
            extra_guard(record, day)
        entry.detail = f"decision={decision}"
        store.conn.execute(
            f"UPDATE {table} SET status = ?, decided_on = ?, decision_reason = ? WHERE id = ?",
            (decision, day, reason.strip(), record["id"]),
        )
    return load(store, code)


def approve(
    store: Store,
    actor: str | None,
    code: str,
    approved_by: str,
    approved_on: str | None = None,
    *,
    entity: str,
    load: Callable[[Store, str], dict[str, Any]],
    guard: Callable[[dict[str, Any], str, str], None],
    detail: Callable[[dict[str, Any], str], str],
    mark: Callable[[Store, dict[str, Any], str, str], None],
) -> dict[str, Any]:
    """Approve one draft record: the domain guard decides whether
    it may approve, ``mark`` records the approval and retires any
    predecessor, all in the audited transaction."""
    approver = clean_text(approved_by, "approved by")
    day = date_or_today(approved_on, "approved on")
    with store.audited(actor, "approve", entity, code) as entry:
        record = load(store, code)
        entry.code = record["code"]
        guard(record, approver, day)
        entry.detail = detail(record, approver)
        mark(store, record, approver, day)
    return load(store, code)
