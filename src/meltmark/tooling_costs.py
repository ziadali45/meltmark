"""Tooling cost depth: fleet-level cost per casting, repair burden
and replacement candidates.

Per-tool amortisation already exists; this rolls it up in one
aggregate query: which tools carry the highest cost per casting,
where repair spend concentrates, and which tools have burned most of
their expected life while still costing more per casting than the
fleet median — the replacement shortlist. Tools without a cost
profile are named, not averaged in.
"""

from typing import Any

from meltmark.store import Store

_FLEET_SQL = (
    "SELECT t.code AS tooling_code, t.kind, t.status, "
    "COALESCE(p.purchase_cost_cents, 0) AS purchase_cost_cents, "
    "p.expected_castings, "
    "COALESCE((SELECT SUM(cost_cents) FROM tooling_repairs r "
    "WHERE r.tooling_id = t.id AND r.status = 'completed'), 0) AS repair_cost_cents, "
    "COALESCE((SELECT SUM(castings) FROM tooling_usage u "
    "WHERE u.tooling_id = t.id), 0) + "
    "COALESCE((SELECT SUM(cavities) FROM molds m WHERE m.pattern_id = t.id "
    "AND m.status IN ('poured', 'shakeout', 'closed')), 0) AS castings_made "
    "FROM tooling t LEFT JOIN tooling_profiles p ON p.tooling_id = t.id "
    "WHERE t.status != 'retired' ORDER BY t.code"
)


def fleet_costs(store: Store) -> dict[str, Any]:
    """Every non-retired tool with its amortisation, ranked by cost
    per casting (milli-cents), plus fleet totals. The arithmetic
    mirrors tooling_life.amortisation exactly."""
    rows: list[dict[str, Any]] = []
    without_profile: list[str] = []
    for tool in store.rows(_FLEET_SQL):
        total_cost = int(tool["purchase_cost_cents"]) + int(tool["repair_cost_cents"])
        expected = tool["expected_castings"]
        if not total_cost and not expected:
            without_profile.append(str(tool["tooling_code"]))
            continue
        castings = int(tool["castings_made"])
        basis = int(expected) if expected else castings
        rows.append(
            {
                **tool,
                "total_cost_cents": total_cost,
                "cost_per_casting_milli_cents": total_cost * 1000 // basis if basis else 0,
                "life_used_bp": castings * 10_000 // int(expected) if expected else None,
                "life_remaining_castings": int(expected) - castings if expected else None,
                "repair_share_bp": (
                    int(tool["repair_cost_cents"]) * 10_000 // total_cost if total_cost else 0
                ),
            }
        )
    rows.sort(key=lambda row: -int(row["cost_per_casting_milli_cents"]))
    total_cost = sum(int(row["total_cost_cents"]) for row in rows)
    total_castings = sum(int(row["castings_made"]) for row in rows)
    costs = sorted(int(row["cost_per_casting_milli_cents"]) for row in rows)
    if not costs:
        median = 0
    elif len(costs) % 2:
        median = costs[len(costs) // 2]
    else:
        median = (costs[len(costs) // 2 - 1] + costs[len(costs) // 2]) // 2
    replacement = [
        row
        for row in rows
        if row["life_used_bp"] is not None
        and int(row["life_used_bp"]) >= 8_000
        and int(row["cost_per_casting_milli_cents"]) > median
    ]
    return {
        "tools": rows,
        "without_profile": without_profile,
        "total_cost_cents": total_cost,
        "total_repair_cents": sum(int(row["repair_cost_cents"]) for row in rows),
        "total_castings": total_castings,
        "fleet_cost_per_casting_milli_cents": (
            total_cost * 1000 // total_castings if total_castings else 0
        ),
        "median_cost_per_casting_milli_cents": median,
        "replacement_candidates": replacement,
    }


def repair_burden_by_kind(store: Store) -> dict[str, Any]:
    """Repair spend concentrated by tool kind, with open repairs."""
    rows = store.rows(
        "SELECT t.kind, COUNT(DISTINCT t.id) AS tools, "
        "COUNT(r.id) AS repairs, "
        "COALESCE(SUM(CASE WHEN r.status = 'completed' THEN r.cost_cents END), 0) "
        "AS repair_cost_cents, "
        "SUM(CASE WHEN r.status = 'open' THEN 1 ELSE 0 END) AS open_repairs "
        "FROM tooling t LEFT JOIN tooling_repairs r ON r.tooling_id = t.id "
        "WHERE t.status != 'retired' GROUP BY t.kind ORDER BY repair_cost_cents DESC"
    )
    total = sum(int(row["repair_cost_cents"]) for row in rows)
    for row in rows:
        row["share_bp"] = int(row["repair_cost_cents"]) * 10_000 // total if total else 0
    return {"by_kind": rows, "total_repair_cents": total}
