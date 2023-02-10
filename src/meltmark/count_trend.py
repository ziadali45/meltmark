"""Count accuracy trend: per-session exact-match series, repeat
variance offenders, and shrinkage direction. Accuracy is exact-match
basis points over counted lines; a session with nothing counted rates
nothing and is excluded, stated in the result.
"""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Store


def session_series(store: Store, kind: str | None = None) -> dict[str, Any]:
    """Closed sessions in schedule order with their accuracy, plus the
    change from first to last so improvement is a number, not a vibe."""
    kind_filter = specs.check_member(kind, specs.COUNT_KINDS, "count kind") if kind else None
    rows = store.rows(
        "SELECT s.code AS session_code, s.kind, s.scheduled_on, s.counted_by, "
        "COUNT(l.id) AS counted_lines, "
        "SUM(CASE WHEN l.counted_qty = l.expected_qty THEN 1 ELSE 0 END) "
        "AS exact_lines, "
        "SUM(ABS(l.counted_qty - l.expected_qty)) AS abs_variance, "
        "SUM(l.counted_qty - l.expected_qty) AS net_variance "
        "FROM count_sessions s JOIN count_lines l ON l.session_id = s.id "
        "WHERE s.status = 'closed' AND l.counted_qty IS NOT NULL "
        "AND (? IS NULL OR s.kind = ?) "
        "GROUP BY s.id ORDER BY s.scheduled_on, s.id",
        (kind_filter, kind_filter),
    )
    for row in rows:
        row["accuracy_bp"] = int(row["exact_lines"]) * 10_000 // int(row["counted_lines"])
    change = None
    if len(rows) >= 2:
        change = int(rows[-1]["accuracy_bp"]) - int(rows[0]["accuracy_bp"])
    return {
        "kind": kind_filter,
        "sessions": rows,
        "session_count": len(rows),
        "accuracy_change_bp": change,
        "latest_accuracy_bp": rows[-1]["accuracy_bp"] if rows else None,
    }


def repeat_offenders(store: Store, min_sessions: int = 2) -> dict[str, Any]:
    """Items that varied in at least min_sessions closed sessions: the
    same stock record wrong twice is a process fault, not bad luck.
    Worst total absolute variance first."""
    if min_sessions < 1:
        raise ValidationError(f"min sessions must be at least 1, got {min_sessions}")
    rows = store.rows(
        "SELECT l.item_kind, l.item_code, COUNT(DISTINCT s.id) AS sessions, "
        "SUM(ABS(l.counted_qty - l.expected_qty)) AS abs_variance, "
        "SUM(l.counted_qty - l.expected_qty) AS net_variance, "
        "MAX(s.scheduled_on) AS last_varied_on "
        "FROM count_lines l JOIN count_sessions s ON s.id = l.session_id "
        "WHERE s.status = 'closed' AND l.counted_qty IS NOT NULL "
        "AND l.counted_qty != l.expected_qty "
        "GROUP BY l.item_kind, l.item_code "
        "HAVING COUNT(DISTINCT s.id) >= ? "
        "ORDER BY abs_variance DESC, l.item_code",
        (min_sessions,),
    )
    return {"min_sessions": min_sessions, "offenders": rows, "offender_count": len(rows)}


def shrinkage(store: Store) -> dict[str, Any]:
    """Net variance direction by item kind across closed sessions:
    persistent negative net is shrinkage, positive is overstatement.
    Units differ by kind, so kinds are never summed together."""
    rows = store.rows(
        "SELECT l.item_kind, l.unit, COUNT(*) AS counted_lines, "
        "SUM(l.counted_qty - l.expected_qty) AS net_variance, "
        "SUM(CASE WHEN l.counted_qty < l.expected_qty THEN 1 ELSE 0 END) "
        "AS short_lines, "
        "SUM(CASE WHEN l.counted_qty > l.expected_qty THEN 1 ELSE 0 END) "
        "AS over_lines "
        "FROM count_lines l JOIN count_sessions s ON s.id = l.session_id "
        "WHERE s.status = 'closed' AND l.counted_qty IS NOT NULL "
        "GROUP BY l.item_kind, l.unit ORDER BY l.item_kind, l.unit"
    )
    for row in rows:
        net = int(row["net_variance"])
        row["direction"] = "shrinkage" if net < 0 else "overstatement" if net > 0 else "balanced"
    return {"by_item_kind": rows}
