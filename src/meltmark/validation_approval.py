"""Validation approval lifecycle: approval after a passing run,
supersession of the predecessor, withdrawal, and the expiry report.
Split from validation.py, which owns protocols, criteria, and runs."""

from datetime import date, timedelta
from typing import Any

from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_text, parse_date
from meltmark.validation import _protocol_row, get_protocol


def approve_protocol(
    store: Store,
    actor: str | None,
    code: str,
    approver: str,
    expires_on: str,
    *,
    approved_on: str | None = None,
) -> dict[str, Any]:
    """Approve after a passing run. Approval supersedes the named
    predecessor in the same transaction, so exactly one protocol of a
    lineage is approved at a time."""
    protocol = _protocol_row(store, code)
    if protocol["status"] != "draft":
        raise ConflictError(f"protocol {protocol['code']} is {protocol['status']}")
    passing = store.aggregate(
        "SELECT COUNT(*) AS n FROM validation_runs WHERE protocol_id = ? AND result = 'pass'",
        (protocol["id"],),
    )
    if int(passing["n"]) == 0:
        raise ConflictError(f"protocol {protocol['code']} has no passing run")
    expiry = parse_date(expires_on, "expires on")
    day = parse_date(approved_on, "approved on") if approved_on else None
    approved_day = day.isoformat() if day else utc_now()[:10]
    if expiry.isoformat() <= approved_day:
        raise ValidationError("expiry must be after the approval date")
    with store.audited(actor, "approve_protocol", "validation_protocol", protocol["code"]) as entry:
        store.conn.execute(
            "UPDATE validation_protocols SET status = 'approved', approved_on = ?, "
            "expires_on = ?, approver = ? WHERE id = ?",
            (approved_day, expiry.isoformat(), clean_text(approver, "approver"), protocol["id"]),
        )
        if protocol["supersedes_code"]:
            store.conn.execute(
                "UPDATE validation_protocols SET status = 'superseded' "
                "WHERE code = ? AND status = 'approved'",
                (protocol["supersedes_code"],),
            )
        entry.detail = f"approved until {expiry.isoformat()}"
    return get_protocol(store, protocol["code"])


def withdraw_protocol(store: Store, actor: str | None, code: str, reason: str) -> dict[str, Any]:
    protocol = _protocol_row(store, code)
    if protocol["status"] in ("superseded", "withdrawn"):
        raise ConflictError(f"protocol {protocol['code']} is {protocol['status']}")
    with store.audited(
        actor, "withdraw_protocol", "validation_protocol", protocol["code"]
    ) as entry:
        store.conn.execute(
            "UPDATE validation_protocols SET status = 'withdrawn' WHERE id = ?",
            (protocol["id"],),
        )
        entry.detail = clean_text(reason, "withdrawal reason")
    return get_protocol(store, protocol["code"])


def validation_report(
    store: Store, *, as_of: str | None = None, warn_days: int = 30
) -> dict[str, Any]:
    """Approved protocols by expiry, drafts without a passing run, and
    protocols whose approval has already lapsed."""
    day = parse_date(as_of, "as of") if as_of else None
    today = day.isoformat() if day else utc_now()[:10]
    approved = store.rows(
        "SELECT code, process_name, validation_kind, expires_on, approver "
        "FROM validation_protocols WHERE status = 'approved' ORDER BY expires_on"
    )
    expired = [row for row in approved if row["expires_on"] < today]
    horizon = (date.fromisoformat(today) + timedelta(days=warn_days)).isoformat()
    expiring = [row for row in approved if today <= row["expires_on"] <= horizon]
    drafts = store.rows(
        "SELECT p.code, p.process_name, p.validation_kind FROM validation_protocols p "
        "WHERE p.status = 'draft' AND NOT EXISTS (SELECT 1 FROM validation_runs r "
        "WHERE r.protocol_id = p.id AND r.result = 'pass') ORDER BY p.code"
    )
    return {
        "as_of": today,
        "approved": approved,
        "expired": expired,
        "expiring_soon": expiring,
        "drafts_without_pass": drafts,
    }
