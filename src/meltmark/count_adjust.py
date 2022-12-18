"""Counting, variance investigation, approved adjustments, session
close, and inventory accuracy reporting for cycle counts."""

from typing import Any

from meltmark import cycle_counts
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from meltmark.units import clean_actor, clean_text


def _session_and_line(
    store: Store, session_code: str, item_code: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    session = cycle_counts.get_session(store, session_code)
    wanted = item_code.strip().upper()
    for line in session["lines"]:
        if line["item_code"].upper() == wanted:
            return session, line
    raise NotFoundError(f"item {item_code!r} is not in count session {session['code']}")


def record_count(
    store: Store,
    actor: str | None,
    session_code: str,
    item_code: str,
    counted_qty: int,
) -> dict[str, Any]:
    """Record a counted quantity. A match closes the line as counted; a
    difference marks it variance for investigation. The first count
    moves the session to counting and names the counter."""
    if counted_qty < 0:
        raise ValidationError(f"counted quantity must not be negative, got {counted_qty}")
    with store.audited(actor, "record_count", "count_session", session_code) as entry:
        session, line = _session_and_line(store, session_code, item_code)
        entry.code = session["code"]
        entry.detail = f"{line['item_code']} counted={counted_qty}"
        if session["status"] == "closed":
            raise ConflictError(f"count session {session['code']} is closed")
        if line["status"] in ("adjusted", "accepted"):
            raise ConflictError(f"line {line['item_code']} is {line['status']}; final")
        new_status = "counted" if counted_qty == line["expected_qty"] else "variance"
        store.conn.execute(
            "UPDATE count_lines SET counted_qty = ?, status = ? "
            "WHERE session_id = ? AND item_kind = ? AND item_code = ?",
            (
                counted_qty,
                new_status,
                session["id"],
                line["item_kind"],
                line["item_code"],
            ),
        )
        if session["status"] == "scheduled":
            store.conn.execute(
                "UPDATE count_sessions SET status = 'counting', counted_by = ? WHERE id = ?",
                (entry.actor, session["id"]),
            )
    return cycle_counts.get_session(store, session_code)


def investigate(
    store: Store, actor: str | None, session_code: str, item_code: str, finding: str
) -> dict[str, Any]:
    """Record the investigation finding for a variance line. A variance
    cannot be adjusted or accepted until somebody explains it."""
    finding = clean_text(finding, "investigation finding")
    with store.audited(actor, "investigate", "count_session", session_code) as entry:
        session, line = _session_and_line(store, session_code, item_code)
        entry.code = session["code"]
        entry.detail = f"{line['item_code']}: {finding}"
        if line["status"] != "variance":
            raise ConflictError(f"line {line['item_code']} is {line['status']}, not variance")
        store.conn.execute(
            "UPDATE count_lines SET investigation = ? WHERE session_id = ? "
            "AND item_kind = ? AND item_code = ?",
            (finding, session["id"], line["item_kind"], line["item_code"]),
        )
        store.conn.execute(
            "UPDATE count_sessions SET status = 'investigating' WHERE id = ? "
            "AND status = 'counting'",
            (session["id"],),
        )
    return cycle_counts.get_session(store, session_code)


def _require_approval(session: dict[str, Any], line: dict[str, Any], approver: str | None) -> str:
    approved_by = clean_actor(approver)
    if line["status"] != "variance":
        raise ConflictError(f"line {line['item_code']} is {line['status']}, not variance")
    if not line["investigation"]:
        raise ConflictError(f"line {line['item_code']} has no investigation finding yet")
    if session["counted_by"] and approved_by == session["counted_by"]:
        raise ConflictError("the counter cannot approve their own variance adjustment")
    return approved_by
