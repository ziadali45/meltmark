"""Core-shop capacity: rated machine capacity against demanded cores,
discounted by each machine's recorded yield.

A machine rated at 100 cores/hour that scraps a tenth of them makes
90 good cores an hour; planning on the rating alone starves the
moulding line. Effective capacity uses the machine's own production
history, and machines with no history are flagged as unproven rather
than assumed perfect.
"""

from typing import Any

from meltmark import core_inventory
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import require_positive


def machine_capacity(store: Store, shift_hours: int = 8) -> list[dict[str, Any]]:
    """Per-machine rated and yield-adjusted capacity for one shift."""
    require_positive(shift_hours, "shift hours")
    rows = store.rows(
        "SELECT m.code, m.name, m.kind, m.status, m.capacity_per_hour, "
        "COALESCE(SUM(p.quantity_good), 0) AS good, "
        "COALESCE(SUM(p.quantity_scrap), 0) AS scrap, "
        "COUNT(p.id) AS batches "
        "FROM core_machines m LEFT JOIN core_production p ON p.machine_id = m.id "
        "GROUP BY m.id ORDER BY m.code"
    )
    for row in rows:
        good, scrap = int(row["good"]), int(row["scrap"])
        total = good + scrap
        row["yield_bp"] = good * 10_000 // total if total else None
        rated = int(row["capacity_per_hour"]) * shift_hours
        row["rated_per_shift"] = rated
        row["effective_per_shift"] = rated * good // total if total else rated
        row["unproven"] = total == 0
        row["available"] = row["status"] == "available"
    return rows


def capacity_plan(
    store: Store, demand_cores: int, shift_hours: int = 8, shifts: int = 1
) -> dict[str, Any]:
    """Whether available core machines can make the demanded good
    cores in the horizon, and which machine binds first."""
    require_positive(demand_cores, "demand cores")
    require_positive(shifts, "shifts")
    machines = machine_capacity(store, shift_hours)
    available = [m for m in machines if m["available"]]
    for machine in available:
        machine["horizon_capacity"] = int(machine["effective_per_shift"]) * shifts
    total_capacity = sum(int(m["horizon_capacity"]) for m in available)
    ranked = sorted(available, key=lambda m: -int(m["horizon_capacity"]))
    # Greedy cover: how many machines the demand actually needs.
    covered, machines_needed = 0, 0
    for machine in ranked:
        if covered >= demand_cores:
            break
        covered += int(machine["horizon_capacity"])
        machines_needed += 1
    return {
        "demand_cores": demand_cores,
        "shift_hours": shift_hours,
        "shifts": shifts,
        "available_machines": len(available),
        "total_effective_capacity": total_capacity,
        "meets_demand": total_capacity >= demand_cores,
        "shortfall_cores": max(0, demand_cores - total_capacity),
        "utilisation_bp": demand_cores * 10_000 // total_capacity if total_capacity else None,
        "machines_needed": machines_needed if total_capacity >= demand_cores else None,
        "unproven_machines": [m["code"] for m in available if m["unproven"]],
        "machines": machines,
    }


def demand_from_orders(store: Store, cores_per_casting: int = 1) -> dict[str, Any]:
    """Core demand implied by open orders: castings still to make,
    times cores per casting, against cores already on hand."""
    if cores_per_casting < 1:
        raise ValidationError(f"cores per casting must be at least 1, got {cores_per_casting}")
    rows = store.rows(
        "SELECT o.part_number, SUM(o.quantity) AS castings "
        "FROM orders o WHERE o.status IN ('confirmed', 'in_production') "
        "GROUP BY o.part_number ORDER BY o.part_number"
    )
    on_hand = {
        row["part_number"]: int(row["on_hand"]) for row in core_inventory.core_inventory(store)
    }
    parts = []
    for row in rows:
        needed = int(row["castings"]) * cores_per_casting
        have = on_hand.get(str(row["part_number"]), 0)
        parts.append(
            {
                "part_number": row["part_number"],
                "castings": int(row["castings"]),
                "cores_needed": needed,
                "cores_on_hand": have,
                "cores_to_make": max(0, needed - have),
            }
        )
    return {
        "cores_per_casting": cores_per_casting,
        "parts": parts,
        "total_cores_to_make": sum(int(p["cores_to_make"]) for p in parts),
    }
