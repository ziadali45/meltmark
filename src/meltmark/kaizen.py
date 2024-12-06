"""Kaizen suggestions: employee improvement ideas evaluated,
implemented through owned actions, and counted only once done.

Annual saving is integer cents. A suggestion approves or rejects
with a reason; implementation actions carry owners and due dates,
and the suggestion implements only when every action is done."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today


def submit_suggestion(
    store: Store,
    actor: str | None,
    code: str,
    title: str,
    category: str,
    proposer: str,
    area: str = "",
    annual_saving_cents: int = 0,
    submitted_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Submit one improvement suggestion for evaluation."""
    cleaned = clean_code(code, "suggestion code")
    heading = clean_text(title, "suggestion title")
    who = clean_text(proposer, "proposer")
    chosen = specs.check_member(category, specs.KAIZEN_CATEGORIES, "category")
    if annual_saving_cents < 0:
        raise ValidationError(f"annual saving must not be negative, got {annual_saving_cents}")
    day = date_or_today(submitted_on, "submitted on")
    with store.audited(actor, "submit", "kaizen_suggestion", cleaned) as entry:
        entry.detail = f"category={chosen} proposer={who}"
        store.insert_unique(
            "INSERT INTO kaizen_suggestions (code, title, area, category, proposer, "
            "submitted_on, annual_saving_cents, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                heading,
                area.strip(),
                chosen,
                who,
                day,
                annual_saving_cents,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "kaizen suggestion",
            cleaned,
        )
    return get_suggestion(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "kaizen_actions", "suggestion_id", "actions", "due_on, code")
    for row in rows:
        actions = row["actions"]
        row["action_count"] = len(actions)
        row["open_actions"] = sum(1 for a in actions if not a["done_on"])
        row["counted_saving_cents"] = (
            int(row["annual_saving_cents"]) if row["status"] == "implemented" else 0
        )
    return rows


def get_suggestion(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM kaizen_suggestions WHERE code = ?",
        code,
        "kaizen suggestion",
        "suggestion code",
    )
    return _decorate(store, [row])[0]


def list_suggestions(store: Store, category: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM kaizen_suggestions",
        [
            specs.member_filter("category = ?", category, specs.KAIZEN_CATEGORIES, "category"),
            specs.member_filter("status = ?", status, specs.KAIZEN_STATUSES, "status"),
        ],
        "submitted_on DESC, code",
    )
    return _decorate(store, rows)


def decide_suggestion(
    store: Store,
    actor: str | None,
    code: str,
    decision: str,
    reason: str = "",
    decided_on: str | None = None,
) -> dict[str, Any]:
    """Approve or reject a submitted suggestion, reason required
    for rejection."""
    if decision not in ("approved", "rejected"):
        raise ValidationError(f"decision must be approved or rejected, got {decision!r}")
    if decision == "rejected" and not reason.strip():
        raise ValidationError("a rejected suggestion needs a decision reason")
    day = date_or_today(decided_on, "decided on")
    with store.audited(actor, "decide", "kaizen_suggestion", code) as entry:
        suggestion = get_suggestion(store, code)
        entry.code = suggestion["code"]
        if suggestion["status"] != "submitted":
            raise ConflictError(
                f"suggestion {suggestion['code']} is {suggestion['status']}; "
                "only a submitted suggestion is decided"
            )
        entry.detail = f"decision={decision}"
        store.conn.execute(
            "UPDATE kaizen_suggestions SET status = ?, decided_on = ?, "
            "decision_reason = ? WHERE id = ?",
            (decision, day, reason.strip(), suggestion["id"]),
        )
    return get_suggestion(store, code)


def add_action(
    store: Store,
    actor: str | None,
    code: str,
    suggestion_code: str,
    description: str,
    owner: str,
    due_on: str | None = None,
) -> dict[str, Any]:
    """Add an implementation action to an approved suggestion,
    moving it to implementing."""
    cleaned = clean_code(code, "action code")
    what = clean_text(description, "action description")
    who = clean_text(owner, "action owner")
    due = date_or_today(due_on, "due on") if due_on else None
    with store.audited(actor, "add_action", "kaizen_suggestion", suggestion_code) as entry:
        suggestion = get_suggestion(store, suggestion_code)
        entry.code = suggestion["code"]
        if suggestion["status"] not in ("approved", "implementing"):
            raise ConflictError(
                f"suggestion {suggestion['code']} is {suggestion['status']}; "
                "actions need an approved suggestion"
            )
        entry.detail = f"owner={who}"
        store.insert_unique(
            "INSERT INTO kaizen_actions (code, suggestion_id, description, owner, "
            "due_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (cleaned, suggestion["id"], what, who, due, entry.actor, utc_now()),
            "kaizen action",
            cleaned,
        )
        store.conn.execute(
            "UPDATE kaizen_suggestions SET status = 'implementing' WHERE id = ?",
            (suggestion["id"],),
        )
    return get_suggestion(store, suggestion_code)


def complete_action(
    store: Store, actor: str | None, code: str, done_on: str | None = None
) -> dict[str, Any]:
    """Mark one action done; when the last open action completes,
    the suggestion implements and its saving starts counting."""
    cleaned = clean_code(code, "action code")
    day = date_or_today(done_on, "done on")
    with store.audited(actor, "complete_action", "kaizen_action", cleaned) as entry:
        action = store.by_code(
            "SELECT a.*, s.code AS suggestion_code FROM kaizen_actions a "
            "JOIN kaizen_suggestions s ON s.id = a.suggestion_id WHERE a.code = ?",
            cleaned,
            "kaizen action",
            "action code",
        )
        entry.code = action["code"]
        if action["done_on"]:
            raise ConflictError(f"action {action['code']} is already done")
        entry.detail = f"suggestion={action['suggestion_code']}"
        store.conn.execute(
            "UPDATE kaizen_actions SET done_on = ? WHERE id = ?", (day, action["id"])
        )
        suggestion = get_suggestion(store, str(action["suggestion_code"]))
        if suggestion["open_actions"] == 0:
            store.conn.execute(
                "UPDATE kaizen_suggestions SET status = 'implemented', "
                "implemented_on = ? WHERE id = ?",
                (day, suggestion["id"]),
            )
    return get_suggestion(store, str(action["suggestion_code"]))


def kaizen_report(store: Store) -> dict[str, Any]:
    """Participation and counted savings: only implemented
    suggestions contribute their annual saving."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS suggestions, SUM(status = 'implemented') AS implemented, "
        "SUM(status = 'rejected') AS rejected, "
        "COALESCE(SUM(CASE WHEN status = 'implemented' "
        "THEN annual_saving_cents ELSE 0 END), 0) AS counted_saving_cents, "
        "COUNT(DISTINCT proposer) AS proposers FROM kaizen_suggestions"
    )
    by_category = store.rows(
        "SELECT category, COUNT(*) AS suggestions, "
        "SUM(status = 'implemented') AS implemented FROM kaizen_suggestions "
        "GROUP BY category ORDER BY category"
    )
    return {
        "suggestions": int(totals["suggestions"]),
        "implemented": int(totals["implemented"] or 0),
        "rejected": int(totals["rejected"] or 0),
        "proposers": int(totals["proposers"]),
        "counted_saving_cents": int(totals["counted_saving_cents"]),
        "by_category": by_category,
    }
