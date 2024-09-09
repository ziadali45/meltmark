"""Yield by pattern: which tooling actually makes good castings.

Good and scrap quantities come from shaken-out lots joined back to
the mold's pattern; gating and riser mass come from the molds, so
metal yield (good casting mass over poured mass) sits beside piece
yield. A pattern with no lots is named, not averaged away.
"""

from typing import Any

from meltmark.store import Store
from meltmark.units import parse_date


def pattern_yield(
    store: Store, since: str | None = None, until: str | None = None
) -> dict[str, Any]:
    """Per-pattern piece and metal yield over a period."""
    start = parse_date(since, "since").isoformat() if since else None
    end = parse_date(until, "until").isoformat() if until else None
    rows = store.rows(
        "SELECT t.code AS tooling_code, t.kind, t.status, "
        "COUNT(DISTINCT m.id) AS molds, "
        "COALESCE(SUM(l.quantity_good), 0) AS good_pieces, "
        "COALESCE(SUM(l.quantity_scrap), 0) AS scrap_pieces, "
        "COALESCE(SUM(m.cavities * m.casting_g), 0) AS casting_g, "
        "COALESCE(SUM(m.gating_g + m.riser_g), 0) AS gating_riser_g, "
        "COALESCE(SUM(m.poured_g), 0) AS poured_g "
        "FROM tooling t "
        "LEFT JOIN molds m ON m.pattern_id = t.id "
        "AND (? IS NULL OR substr(m.created_at, 1, 10) >= ?) "
        "AND (? IS NULL OR substr(m.created_at, 1, 10) <= ?) "
        "LEFT JOIN lots l ON l.mold_id = m.id "
        "GROUP BY t.code, t.kind, t.status ORDER BY t.code",
        (start, start, end, end),
    )
    patterns = []
    without_lots = []
    for row in rows:
        pieces = int(row["good_pieces"]) + int(row["scrap_pieces"])
        if not pieces:
            without_lots.append(str(row["tooling_code"]))
        patterns.append(
            {
                **row,
                "piece_yield_bp": (int(row["good_pieces"]) * 10_000 // pieces if pieces else None),
                "metal_yield_bp": (
                    int(row["casting_g"]) * 10_000 // int(row["poured_g"])
                    if row["poured_g"]
                    else None
                ),
                "gating_share_bp": (
                    int(row["gating_riser_g"]) * 10_000 // int(row["poured_g"])
                    if row["poured_g"]
                    else None
                ),
            }
        )
    ranked = sorted(
        (row for row in patterns if row["piece_yield_bp"] is not None),
        key=lambda row: int(row["piece_yield_bp"]),
    )
    return {
        "since": start,
        "until": end,
        "patterns": patterns,
        "worst_piece_yield": ranked[:5],
        "patterns_without_lots": without_lots,
        "total_good_pieces": sum(int(row["good_pieces"]) for row in patterns),
        "total_scrap_pieces": sum(int(row["scrap_pieces"]) for row in patterns),
    }
