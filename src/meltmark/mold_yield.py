"""Mold yield by pattern: casting mass against metal poured.

Gating and risers are necessary metal, but their share decides
melting cost per good casting. Patterns are ranked by realised
yield so rigging improvements target the worst offenders.
"""

from typing import Any

from meltmark.store import Store


def mold_yield(store: Store) -> dict[str, Any]:
    rows = store.rows(
        "SELECT COALESCE(t.code, '(no pattern)') AS pattern_code, "
        "COUNT(*) AS molds, "
        "SUM(m.cavities * m.casting_g) AS casting_g, "
        "SUM(m.gating_g) AS gating_g, "
        "SUM(m.riser_g) AS riser_g, "
        "SUM(m.poured_g) AS poured_g "
        "FROM molds m LEFT JOIN tooling t ON t.id = m.pattern_id "
        "WHERE m.poured_g IS NOT NULL AND m.poured_g > 0 "
        "GROUP BY pattern_code"
    )
    patterns = []
    for row in rows:
        poured = int(row["poured_g"])
        row["yield_bp"] = int(row["casting_g"]) * 10_000 // poured if poured else None
        row["gating_bp"] = int(row["gating_g"]) * 10_000 // poured if poured else None
        row["riser_bp"] = int(row["riser_g"]) * 10_000 // poured if poured else None
        patterns.append(row)
    patterns.sort(key=lambda row: (row["yield_bp"] is None, row["yield_bp"]))
    total_poured = sum(int(row["poured_g"]) for row in patterns)
    total_casting = sum(int(row["casting_g"]) for row in patterns)
    return {
        "patterns": patterns,
        "overall_yield_bp": (total_casting * 10_000 // total_poured if total_poured else None),
    }
