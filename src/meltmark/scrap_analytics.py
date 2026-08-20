"""Scrap analytics: where castings die, by reason, step and
lot, and how concentrated the loss is.

Scrap is recorded per lot with a reason code and the step
that found it. Aggregating those events shows whether loss
is a broad process drift or a few lots carrying most of the
damage, which decides whether to fix the process or the
pattern."""

from typing import Any

from meltmark.store import Store


def _with_share(rows: list[dict[str, Any]], total: int) -> list[dict[str, Any]]:
    for row in rows:
        row["share_bp"] = int(row["quantity"]) * 10_000 // total if total else 0
    return rows


def total_scrap(store: Store) -> int:
    """Total scrapped quantity across every recorded event."""
    row = store.one("SELECT COALESCE(SUM(quantity), 0) AS q FROM scrap_events")
    return int(row["q"]) if row else 0


def reason_profiles(store: Store) -> list[dict[str, Any]]:
    """Scrapped quantity, event count and affected lots per
    reason code, worst first."""
    rows = store.rows(
        "SELECT reason_code, SUM(quantity) AS quantity, COUNT(*) AS events, "
        "COUNT(DISTINCT lot_id) AS lots FROM scrap_events "
        "GROUP BY reason_code ORDER BY quantity DESC, reason_code"
    )
    return _with_share(rows, total_scrap(store))


def step_profiles(store: Store) -> list[dict[str, Any]]:
    """Scrapped quantity per step that found it; a blank step
    is reported as unrecorded rather than hidden."""
    rows = store.rows(
        "SELECT CASE WHEN step = '' THEN 'unrecorded' ELSE step END AS step, "
        "SUM(quantity) AS quantity, COUNT(*) AS events "
        "FROM scrap_events GROUP BY step ORDER BY quantity DESC, step"
    )
    return _with_share(rows, total_scrap(store))


def lot_profiles(store: Store, limit: int = 20) -> list[dict[str, Any]]:
    """The lots carrying the most scrap, with their dominant
    reason, so a few bad lots cannot hide in the average."""
    if limit < 1:
        raise ValueError(f"limit must be positive, got {limit}")
    rows = store.rows(
        "SELECT l.code AS lot_code, SUM(s.quantity) AS quantity, "
        "COUNT(*) AS events FROM scrap_events s "
        "JOIN lots l ON l.id = s.lot_id "
        "GROUP BY l.code ORDER BY quantity DESC, l.code LIMIT ?",
        (limit,),
    )
    total = total_scrap(store)
    for row in rows:
        dominant = store.one(
            "SELECT s.reason_code FROM scrap_events s "
            "JOIN lots l ON l.id = s.lot_id WHERE l.code = ? "
            "GROUP BY s.reason_code ORDER BY SUM(s.quantity) DESC, s.reason_code "
            "LIMIT 1",
            (row["lot_code"],),
        )
        row["dominant_reason"] = dominant["reason_code"] if dominant else None
        row["share_bp"] = int(row["quantity"]) * 10_000 // total if total else 0
    return rows


def concentration(store: Store) -> dict[str, Any]:
    """How much of all scrap the five worst lots carry, in
    basis points: above half means the loss is lot-specific,
    not a general drift."""
    total = total_scrap(store)
    worst = lot_profiles(store, limit=5)
    carried = sum(int(row["quantity"]) for row in worst)
    return {
        "total_quantity": total,
        "worst_lots": [row["lot_code"] for row in worst],
        "worst_quantity": carried,
        "worst_share_bp": carried * 10_000 // total if total else 0,
        "lot_specific": bool(total) and carried * 2 > total,
    }


def report(store: Store) -> dict[str, Any]:
    """Scrap picture: total loss, worst reason and step,
    concentration in the worst lots, and the profiles."""
    reasons = reason_profiles(store)
    steps = step_profiles(store)
    conc = concentration(store)
    return {
        "total_quantity": conc["total_quantity"],
        "worst_reason": reasons[0]["reason_code"] if reasons else None,
        "worst_step": steps[0]["step"] if steps else None,
        "lot_specific": conc["lot_specific"],
        "worst_share_bp": conc["worst_share_bp"],
        "reasons": reasons,
        "steps": steps,
        "lots": lot_profiles(store),
    }
