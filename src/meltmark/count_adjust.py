"""Counting, variance investigation, approved adjustments, session
close, and inventory accuracy reporting for cycle counts."""

from typing import Any

from meltmark import cycle_counts, materials, specs, tooling
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store, utc_now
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


def adjust_line(
    store: Store,
    actor: str | None,
    session_code: str,
    item_code: str,
    approver: str | None,
) -> dict[str, Any]:
    """Apply an investigated variance to inventory with a second actor's
    approval. Material lots adjust through the lot adjustment path;
    core stock through an inventory adjustment record; a missing tool
    goes to maintenance until it is found or retired."""
    with store.audited(actor, "adjust_count", "count_session", session_code) as entry:
        session, line = _session_and_line(store, session_code, item_code)
        entry.code = session["code"]
        approved_by = _require_approval(session, line, approver)
        delta = int(line["counted_qty"]) - int(line["expected_qty"])
        entry.detail = f"{line['item_code']} delta={delta} approved_by={approved_by}"
        if line["item_kind"] == "material_lot":
            materials.adjust_lot(
                store,
                entry.actor,
                line["item_code"],
                delta,
                f"cycle count {session['code']}: {line['investigation']}",
            )
        elif line["item_kind"] == "core_part":
            store.insert_unique(
                "INSERT INTO inventory_adjustments (code, item_kind, item_code, "
                "delta_qty, reason, approved_by, actor, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    f"ADJ-{session['code']}-{line['item_code']}",
                    "core_part",
                    line["item_code"],
                    delta,
                    line["investigation"],
                    approved_by,
                    entry.actor,
                    utc_now(),
                ),
                "inventory adjustment",
                line["item_code"],
            )
        elif line["item_kind"] == "finished_stock":
            stock = store.one_or_raise(
                "SELECT f.id, f.quantity, b.code AS bin_code FROM finished_stock f "
                "JOIN warehouse_bins b ON b.id = f.bin_id WHERE f.code = ?",
                (line["item_code"],),
                "finished stock",
                line["item_code"],
            )
            store.conn.execute(
                "UPDATE finished_stock SET quantity = ? WHERE id = ?",
                (int(line["counted_qty"]), stock["id"]),
            )
            store.insert_unique(
                "INSERT INTO stock_movements (code, stock_id, kind, quantity, "
                "from_bin, to_bin, shipment_code, notes, actor, created_at) "
                "VALUES (?, ?, 'adjust', ?, ?, ?, '', ?, ?, ?)",
                (
                    f"MOV-{session['code']}-{line['item_code']}",
                    stock["id"],
                    delta,
                    stock["bin_code"],
                    stock["bin_code"],
                    f"cycle count {session['code']}: {line['investigation']}",
                    entry.actor,
                    utc_now(),
                ),
                "stock movement",
                line["item_code"],
            )
        elif delta < 0:
            tool = tooling.get_tooling(store, line["item_code"])
            if tool["status"] == "available":
                store.conn.execute(
                    "UPDATE tooling SET status = 'maintenance' WHERE id = ?",
                    (tool["id"],),
                )
        store.conn.execute(
            "UPDATE count_lines SET status = 'adjusted', approved_by = ? "
            "WHERE session_id = ? AND item_kind = ? AND item_code = ?",
            (approved_by, session["id"], line["item_kind"], line["item_code"]),
        )
    return cycle_counts.get_session(store, session_code)


def accept_line(
    store: Store, actor: str | None, session_code: str, item_code: str, approver: str | None
) -> dict[str, Any]:
    """Accept an investigated variance without adjusting inventory, with
    the same second-actor approval an adjustment needs."""
    with store.audited(actor, "accept_count", "count_session", session_code) as entry:
        session, line = _session_and_line(store, session_code, item_code)
        entry.code = session["code"]
        approved_by = _require_approval(session, line, approver)
        entry.detail = f"{line['item_code']} accepted approved_by={approved_by}"
        store.conn.execute(
            "UPDATE count_lines SET status = 'accepted', approved_by = ? "
            "WHERE session_id = ? AND item_kind = ? AND item_code = ?",
            (approved_by, session["id"], line["item_kind"], line["item_code"]),
        )
    return cycle_counts.get_session(store, session_code)


def close_session(store: Store, actor: str | None, session_code: str) -> dict[str, Any]:
    """Close a session only when every line is counted and every
    variance resolved; an open variance cannot be closed away."""
    with store.audited(actor, "close_count", "count_session", session_code) as entry:
        session = cycle_counts.get_session(store, session_code)
        entry.code = session["code"]
        if session["status"] == "closed":
            raise ConflictError(f"count session {session['code']} is already closed")
        pending = [line for line in session["lines"] if line["status"] == "pending"]
        if pending:
            raise ConflictError(
                f"count session {session['code']} has {len(pending)} uncounted lines"
            )
        open_variance = [line for line in session["lines"] if line["status"] == "variance"]
        if open_variance:
            raise ConflictError(
                f"count session {session['code']} has {len(open_variance)} unresolved variances"
            )
        entry.detail = f"{session['line_count']} lines"
        store.conn.execute(
            "UPDATE count_sessions SET status = 'closed', closed_at = ? WHERE id = ?",
            (utc_now(), session["id"]),
        )
    return cycle_counts.get_session(store, session_code)


def accuracy_report(store: Store, kind: str | None = None) -> dict[str, Any]:
    """Inventory accuracy across counted lines: exact-match rate and
    variance magnitude by item kind, aggregated in SQL."""
    kind_filter = specs.check_member(kind, specs.COUNT_KINDS, "count kind") if kind else None
    rows = store.rows(
        "SELECT l.item_kind, COUNT(*) AS counted_lines, "
        "SUM(CASE WHEN l.counted_qty = l.expected_qty THEN 1 ELSE 0 END) "
        "AS exact_lines, "
        "SUM(ABS(l.counted_qty - l.expected_qty)) AS abs_variance "
        "FROM count_lines l JOIN count_sessions s ON s.id = l.session_id "
        "WHERE l.counted_qty IS NOT NULL AND (? IS NULL OR s.kind = ? OR s.kind = 'all') "
        "GROUP BY l.item_kind ORDER BY l.item_kind",
        (kind_filter, kind_filter),
    )
    total_counted = sum(int(row["counted_lines"]) for row in rows)
    total_exact = sum(int(row["exact_lines"]) for row in rows)
    for row in rows:
        row["accuracy_bp"] = int(row["exact_lines"]) * 10_000 // int(row["counted_lines"])
    return {
        "kind": kind_filter,
        "by_item_kind": rows,
        "counted_lines": total_counted,
        "exact_lines": total_exact,
        "accuracy_bp": total_exact * 10_000 // total_counted if total_counted else 0,
    }
