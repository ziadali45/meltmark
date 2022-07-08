"""Returns: leftover metal from completed pours, charged into later heats.

Available returns are derived, never stored: a completed pour's leftover
minus every recorded consumption. Using returns writes both the charge line
and the consumption in one transaction, so stock cannot be spent twice."""

from typing import Any

from meltmark import heats, pouring
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_actor, clean_code, require_positive


def list_returns(store: Store, alloy_code: str | None = None) -> list[dict[str, Any]]:
    alloy = clean_code(alloy_code, "alloy code") if alloy_code else None
    return store.rows(
        "SELECT p.code AS pour_code, h.code AS heat_code, a.code AS alloy_code, "
        "p.leftover_g, COALESCE(SUM(rc.mass_g), 0) AS consumed_g, "
        "p.leftover_g - COALESCE(SUM(rc.mass_g), 0) AS available_g "
        "FROM pours p JOIN heats h ON h.id = p.heat_id JOIN alloys a ON a.id = h.alloy_id "
        "LEFT JOIN return_consumptions rc ON rc.pour_id = p.id "
        "WHERE p.status = 'completed' AND p.leftover_g > 0 "
        "AND (? IS NULL OR a.code = ?) GROUP BY p.id ORDER BY p.code",
        (alloy, alloy),
    )


def available_g(store: Store, pour_code: str) -> int:
    pour = pouring.get_pour(store, pour_code)
    if pour["status"] != "completed" or not pour["leftover_g"]:
        return 0
    row = store.one(
        "SELECT COALESCE(SUM(mass_g), 0) AS g FROM return_consumptions WHERE pour_id = ?",
        (pour["id"],),
    )
    assert row is not None
    return int(pour["leftover_g"]) - int(row["g"])


def use_returns(
    store: Store, actor: str | None, pour_code: str, heat_code: str, mass_g: int
) -> dict[str, Any]:
    """Charge returns from one pour into a planned heat of the same alloy.
    The charge line names its source pour, keeping the metal traceable."""
    who = clean_actor(actor)
    require_positive(mass_g, "returns mass")
    with store.transaction():
        pour = pouring.get_pour(store, pour_code)
        if pour["status"] != "completed":
            raise ConflictError(f"pour {pour['code']} is {pour['status']}; no returns yet")
        heat = heats.get_heat(store, heat_code)
        if heat["alloy_id"] != pour["alloy_id"]:
            raise ConflictError(
                f"returns are alloy {pour['alloy_code']}, heat {heat['code']} "
                f"is {heat['alloy_code']}"
            )
        available = available_g(store, pour["code"])
        if mass_g > available:
            raise ConflictError(
                f"pour {pour['code']} has {available} g of returns available, "
                f"cannot charge {mass_g} g"
            )
        heats.add_charge(
            store,
            who,
            heat["code"],
            "returns",
            f"Returns from pour {pour['code']} (heat {pour['heat_code']})",
            mass_g,
        )
        store.conn.execute(
            "INSERT INTO return_consumptions (pour_id, heat_id, mass_g, created_at) "
            "VALUES (?, ?, ?, ?)",
            (pour["id"], heat["id"], mass_g, utc_now()),
        )
        store.audit(who, "use_returns", "pour", pour["code"], f"heat={heat['code']} {mass_g}g")
    return {
        "pour_code": pour["code"],
        "heat_code": heat["code"],
        "charged_g": mass_g,
        "available_g": available_g(store, pour["code"]),
    }
