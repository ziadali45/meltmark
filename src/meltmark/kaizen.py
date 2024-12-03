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
