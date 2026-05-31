"""Charge analytics: what the melt shop actually puts in the
furnace, by material kind, and what each heat's charge cost
per kilogram poured.

Charge lines record mass and cost per kilogram for every
material added to a heat. Aggregating them shows the real
charge mix against the intended one, and whether returns and
scrap are displacing bought metal or merely supplementing
it."""

from typing import Any

from meltmark.store import Store


def _line_cost_cents(mass_g: int, cents_per_kg: int) -> int:
    """One charge line's cost in cents, rounded down to the
    whole cent the ledger can carry."""
    return mass_g * cents_per_kg // 1000


def charge_rows(store: Store) -> list[dict[str, Any]]:
    """Every charge line with its heat and computed cost."""
    rows = store.rows(
        "SELECT h.code AS heat_code, c.kind, c.description, c.mass_g, "
        "c.cost_cents_per_kg FROM charge_lines c "
        "JOIN heats h ON h.id = c.heat_id ORDER BY h.code, c.id"
    )
    for row in rows:
        row["cost_cents"] = _line_cost_cents(int(row["mass_g"]), int(row["cost_cents_per_kg"]))
    return rows


def kind_profiles(store: Store) -> list[dict[str, Any]]:
    """Mass, cost and share of the whole charge per material
    kind, heaviest first, with the weighted average cost per
    kilogram each kind actually carried."""
    rows = charge_rows(store)
    total_mass = sum(int(row["mass_g"]) for row in rows)
    by_kind: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_kind.setdefault(str(row["kind"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for kind, lines in by_kind.items():
        mass = sum(int(line["mass_g"]) for line in lines)
        cost = sum(int(line["cost_cents"]) for line in lines)
        profiles.append(
            {
                "kind": kind,
                "lines": len(lines),
                "mass_g": mass,
                "share_bp": mass * 10_000 // total_mass if total_mass else 0,
                "cost_cents": cost,
                "avg_cents_per_kg": cost * 1000 // mass if mass else 0,
                "heats": sorted({str(line["heat_code"]) for line in lines}),
            }
        )
    profiles.sort(key=lambda p: (-int(p["mass_g"]), str(p["kind"])))
    return profiles


def heat_profiles(store: Store) -> list[dict[str, Any]]:
    """Charge mass and cost per heat, with returns share and
    cost per kilogram of charge, dearest heat first."""
    rows = charge_rows(store)
    by_heat: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_heat.setdefault(str(row["heat_code"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for heat_code, lines in by_heat.items():
        mass = sum(int(line["mass_g"]) for line in lines)
        cost = sum(int(line["cost_cents"]) for line in lines)
        returns = sum(int(line["mass_g"]) for line in lines if line["kind"] == "returns")
        profiles.append(
            {
                "heat_code": heat_code,
                "lines": len(lines),
                "mass_g": mass,
                "cost_cents": cost,
                "cost_per_kg_cents": cost * 1000 // mass if mass else 0,
                "returns_share_bp": returns * 10_000 // mass if mass else 0,
                "kinds": sorted({str(line["kind"]) for line in lines}),
            }
        )
    profiles.sort(key=lambda p: (-int(p["cost_cents"]), str(p["heat_code"])))
    return profiles


def report(store: Store) -> dict[str, Any]:
    """Charge picture: total mass and cost, the dominant
    material kind, overall returns share, and heats whose
    charge carries no returns at all."""
    rows = charge_rows(store)
    kinds = kind_profiles(store)
    heats = heat_profiles(store)
    total_mass = sum(int(row["mass_g"]) for row in rows)
    returns_mass = sum(int(row["mass_g"]) for row in rows if row["kind"] == "returns")
    return {
        "lines": len(rows),
        "heats": len(heats),
        "mass_g": total_mass,
        "cost_cents": sum(int(row["cost_cents"]) for row in rows),
        "dominant_kind": kinds[0]["kind"] if kinds else None,
        "returns_share_bp": returns_mass * 10_000 // total_mass if total_mass else 0,
        "heats_without_returns": [
            heat["heat_code"] for heat in heats if heat["returns_share_bp"] == 0
        ],
        "kinds": kinds,
        "heat_profiles": heats,
    }
