"""Cycle counts: scheduled counts of material lots, tooling, core
stock and finished warehouse stock, with expected quantities
snapshotted when the session is created, variances investigated, and
adjustments approved by a second actor before they touch inventory.
"""

from typing import Any

from meltmark import core_inventory, specs
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, parse_date


def _snapshot_lines(store: Store, kind: str) -> list[tuple[str, str, int, str]]:
    lines: list[tuple[str, str, int, str]] = []
    if kind in ("material", "all"):
        for row in store.rows("SELECT code, remaining_g FROM material_lots ORDER BY code"):
            lines.append(("material_lot", row["code"], int(row["remaining_g"]), "g"))
    if kind in ("tooling", "all"):
        for row in store.rows("SELECT code FROM tooling WHERE status != 'retired' ORDER BY code"):
            lines.append(("tooling", row["code"], 1, "count"))
    if kind in ("core", "all"):
        for row in core_inventory.core_inventory(store):
            lines.append(("core_part", row["part_number"], int(row["on_hand"]), "count"))
    if kind in ("finished", "all"):
        for row in store.rows(
            "SELECT code, quantity FROM finished_stock WHERE quantity > 0 ORDER BY code"
        ):
            lines.append(("finished_stock", row["code"], int(row["quantity"]), "count"))
    return lines


def create_session(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    scheduled_on: str,
    notes: str = "",
) -> dict[str, Any]:
    """Schedule a count and snapshot expected quantities now, so later
    movements do not rewrite what the counter was asked to verify."""
    code = clean_code(code, "count session code")
    kind = specs.check_member(kind, specs.COUNT_KINDS, "count kind")
    scheduled_day = parse_date(scheduled_on, "scheduled on")
    with store.audited(actor, "create", "count_session", code) as entry:
        entry.detail = f"kind={kind}"
        session_id = store.insert_unique(
            "INSERT INTO count_sessions (code, kind, scheduled_on, notes, "
            "created_at) VALUES (?, ?, ?, ?, ?)",
            (code, kind, scheduled_day.isoformat(), notes.strip(), utc_now()),
            "count session",
            code,
        )
        for item_kind, item_code, expected, unit in _snapshot_lines(store, kind):
            store.conn.execute(
                "INSERT INTO count_lines (session_id, item_kind, item_code, "
                "expected_qty, unit) VALUES (?, ?, ?, ?, ?)",
                (session_id, item_kind, item_code, expected, unit),
            )
    return get_session(store, code)


def get_session(store: Store, code: str) -> dict[str, Any]:
    session = store.by_code("SELECT * FROM count_sessions WHERE code = ?", code, "count session")
    session["lines"] = store.rows(
        "SELECT item_kind, item_code, expected_qty, counted_qty, unit, "
        "status, investigation, approved_by, "
        "CASE WHEN counted_qty IS NULL THEN NULL "
        "ELSE counted_qty - expected_qty END AS variance "
        "FROM count_lines WHERE session_id = ? ORDER BY item_kind, item_code",
        (session["id"],),
    )
    session["line_count"] = len(session["lines"])
    session["counted_lines"] = sum(
        1 for line in session["lines"] if line["counted_qty"] is not None
    )
    session["variance_lines"] = sum(1 for line in session["lines"] if line["status"] == "variance")
    return session


def list_sessions(
    store: Store, status: str | None = None, kind: str | None = None
) -> list[dict[str, Any]]:
    status_filter = (
        specs.check_member(status, specs.COUNT_SESSION_STATUSES, "session status")
        if status
        else None
    )
    kind_filter = specs.check_member(kind, specs.COUNT_KINDS, "count kind") if kind else None
    return store.rows(
        "SELECT s.*, COUNT(l.id) AS line_count, "
        "SUM(CASE WHEN l.counted_qty IS NOT NULL THEN 1 ELSE 0 END) AS counted_lines, "
        "SUM(CASE WHEN l.status = 'variance' THEN 1 ELSE 0 END) AS variance_lines "
        "FROM count_sessions s LEFT JOIN count_lines l ON l.session_id = s.id "
        "WHERE (? IS NULL OR s.status = ?) AND (? IS NULL OR s.kind = ?) "
        "GROUP BY s.id ORDER BY s.scheduled_on, s.code",
        (status_filter, status_filter, kind_filter, kind_filter),
    )
