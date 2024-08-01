"""Charge mix composition by alloy: what actually goes in the furnace.

Charge lines are summed by kind per alloy so melters see the
returns, pig iron, scrap and ferro-alloy shares behind each
grade, and where charge cost concentrates.
"""

from typing import Any

from meltmark.store import Store


def charge_mix(store: Store, alloy_code: str | None = None) -> dict[str, Any]:
    clause = "WHERE a.code = ? " if alloy_code else ""
    params: tuple[str, ...] = (alloy_code,) if alloy_code else ()
    rows = store.rows(
        "SELECT a.code AS alloy_code, cl.kind, COUNT(*) AS lines, "
        "SUM(cl.mass_g) AS mass_g, "
        "SUM(cl.mass_g * cl.cost_cents_per_kg / 1000) AS cost_cents "
        "FROM charge_lines cl "
        "JOIN heats h ON h.id = cl.heat_id "
        "JOIN alloys a ON a.id = h.alloy_id "
        f"{clause}"
        "GROUP BY a.code, cl.kind ORDER BY a.code, mass_g DESC",
        params,
    )
    alloys: dict[str, dict[str, Any]] = {}
    for row in rows:
        entry = alloys.setdefault(
            str(row["alloy_code"]),
            {"alloy_code": row["alloy_code"], "total_mass_g": 0, "kinds": []},
        )
        entry["total_mass_g"] += int(row["mass_g"])
        entry["kinds"].append(row)
    for entry in alloys.values():
        total = entry["total_mass_g"]
        for kind in entry["kinds"]:
            kind["share_bp"] = int(kind["mass_g"]) * 10_000 // total if total else None
    return {"alloys": list(alloys.values())}
