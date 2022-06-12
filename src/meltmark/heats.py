"""Heats: one furnace load of one alloy, its charge composition, and the
mass balance when it is poured. Charge mass may never exceed furnace
capacity; melting consumes one heat of refractory lining life."""

import sqlite3
from typing import Any

from meltmark import alloys, furnaces, specs
from meltmark.errors import ConflictError, NotFoundError, TransitionError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_actor,
    clean_code,
    clean_text,
    require_non_negative,
    require_positive,
)

_SELECT = (
    "SELECT h.*, f.code AS furnace_code, f.capacity_g, a.code AS alloy_code "
    "FROM heats h JOIN furnaces f ON f.id = h.furnace_id "
    "JOIN alloys a ON a.id = h.alloy_id "
)


def create_heat(
    store: Store, actor: str | None, code: str, furnace_code: str, alloy_code: str
) -> dict[str, Any]:
    who = clean_actor(actor)
    code = clean_code(code, "heat code")
    with store.transaction():
        furnace = furnaces.require_available(store, furnace_code)
        alloy = alloys.require_alloy(store, alloy_code, active=True)
        try:
            store.conn.execute(
                "INSERT INTO heats (code, furnace_id, alloy_id, created_at) VALUES (?, ?, ?, ?)",
                (code, furnace["id"], alloy["id"], utc_now()),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"heat code already exists: {code}") from exc
        store.audit(who, "create", "heat", code, f"furnace={furnace['code']} alloy={alloy['code']}")
    return get_heat(store, code)


def charge_totals(store: Store, heat_id: int) -> dict[str, int]:
    row = store.one(
        "SELECT COALESCE(SUM(mass_g), 0) AS mass_g, "
        "COALESCE(SUM(mass_g * cost_cents_per_kg), 0) AS cost_milli_cents, "
        "COUNT(*) AS lines FROM charge_lines WHERE heat_id = ?",
        (heat_id,),
    )
    assert row is not None
    # cost is stored per kilogram; mass_g * cents_per_kg is milli-cents.
    # Refuse to round: the caller sees exact milli-cents and whole cents only
    # when the division is exact, otherwise the remainder is reported too.
    total_mc = int(row["cost_milli_cents"])
    return {
        "charge_mass_g": int(row["mass_g"]),
        "charge_lines": int(row["lines"]),
        "charge_cost_cents": total_mc // 1000,
        "charge_cost_remainder_milli_cents": total_mc % 1000,
    }


def get_heat(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "heat code")
    row = store.one(_SELECT + "WHERE h.code = ?", (code,))
    if row is None:
        raise NotFoundError(f"heat not found: {code}")
    row["charge"] = store.rows(
        "SELECT kind, description, mass_g, cost_cents_per_kg FROM charge_lines "
        "WHERE heat_id = ? ORDER BY id",
        (row["id"],),
    )
    row.update(charge_totals(store, row["id"]))
    row["capacity_used_bp"] = (
        row["charge_mass_g"] * 10_000 // row["capacity_g"] if row["capacity_g"] else 0
    )
    row["allowed_transitions"] = list(specs.HEAT_TRANSITIONS[row["status"]])
    if row["status"] == "poured" and row["charge_mass_g"] > 0:
        row["yield_bp"] = row["good_g"] * 10_000 // row["charge_mass_g"]
        row["loss_g"] = row["charge_mass_g"] - row["good_g"] - row["returns_g"]
    else:
        row["yield_bp"] = None
        row["loss_g"] = None
    return row


def list_heats(
    store: Store, status: str | None = None, alloy_code: str | None = None
) -> list[dict[str, Any]]:
    s = specs.check_member(status, specs.HEAT_STATUSES, "status") if status else None
    alloy = clean_code(alloy_code, "alloy code") if alloy_code else None
    # One grouped query for the list; charge lines are only loaded by get_heat.
    return store.rows(
        "SELECT h.*, f.code AS furnace_code, f.capacity_g, a.code AS alloy_code, "
        "COALESCE(SUM(c.mass_g), 0) AS charge_mass_g, COUNT(c.id) AS charge_lines "
        "FROM heats h JOIN furnaces f ON f.id = h.furnace_id "
        "JOIN alloys a ON a.id = h.alloy_id "
        "LEFT JOIN charge_lines c ON c.heat_id = h.id "
        "WHERE (? IS NULL OR h.status = ?) AND (? IS NULL OR a.code = ?) "
        "GROUP BY h.id ORDER BY h.code",
        (s, s, alloy, alloy),
    )


def add_charge(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    description: str,
    mass_g: int,
    cost_cents_per_kg: int = 0,
) -> dict[str, Any]:
    """Add one charge material line. Only a planned heat can still be charged,
    and the running total may never exceed the furnace capacity — both are
    re-read inside the transaction."""
    who = clean_actor(actor)
    kind = specs.check_member(kind, specs.CHARGE_KINDS, "charge kind")
    description = clean_text(description, "charge description")
    require_positive(mass_g, "charge mass")
    require_non_negative(cost_cents_per_kg, "charge cost per kg")
    with store.transaction():
        heat = get_heat(store, code)
        if heat["status"] != "planned":
            raise ConflictError(f"heat {heat['code']} is {heat['status']}; charge is closed")
        new_total = heat["charge_mass_g"] + mass_g
        if new_total > heat["capacity_g"]:
            raise ConflictError(
                f"charge would total {new_total} g, over furnace "
                f"{heat['furnace_code']} capacity {heat['capacity_g']} g"
            )
        store.conn.execute(
            "INSERT INTO charge_lines (heat_id, kind, description, mass_g, cost_cents_per_kg) "
            "VALUES (?, ?, ?, ?, ?)",
            (heat["id"], kind, description, mass_g, cost_cents_per_kg),
        )
        store.audit(who, "add_charge", "heat", heat["code"], f"{kind} {mass_g}g")
    return get_heat(store, code)


def transition(store: Store, actor: str | None, code: str, target: str) -> dict[str, Any]:
    """planned -> melted -> poured, or cancel before pouring. Melting needs a
    non-empty charge and consumes one heat of lining life in the same
    transaction. Pouring goes through record_outcome, which carries the
    mass balance, so a bare transition to poured is refused."""
    who = clean_actor(actor)
    target = specs.check_member(target, specs.HEAT_STATUSES, "status")
    if target == "poured":
        raise ValidationError("record the pour with its outcome masses, not a bare transition")
    with store.transaction():
        heat = get_heat(store, code)
        allowed = specs.HEAT_TRANSITIONS[heat["status"]]
        if target not in allowed:
            raise TransitionError(
                f"heat {heat['code']} cannot go {heat['status']} -> {target}; "
                f"allowed: {', '.join(allowed) or 'none (terminal)'}"
            )
        if target == "melted":
            if heat["charge_mass_g"] <= 0:
                raise ConflictError(f"heat {heat['code']} has no charge to melt")
            furnaces.record_heat_on_lining(store, heat["furnace_id"])
        store.conn.execute("UPDATE heats SET status = ? WHERE id = ?", (target, heat["id"]))
        store.audit(who, "transition", "heat", heat["code"], f"{heat['status']} -> {target}")
    return get_heat(store, code)


def record_outcome(
    store: Store,
    actor: str | None,
    code: str,
    poured_g: int,
    good_g: int,
    returns_g: int,
) -> dict[str, Any]:
    """Close a melted heat with its mass balance. Good castings plus returns
    cannot exceed what was poured, and poured cannot exceed the charge;
    the remainder is melt loss, derived in get_heat, never stored."""
    who = clean_actor(actor)
    require_positive(poured_g, "poured mass")
    require_non_negative(good_g, "good casting mass")
    require_non_negative(returns_g, "returns mass")
    if good_g + returns_g > poured_g:
        raise ValidationError(
            f"good ({good_g} g) + returns ({returns_g} g) exceeds poured ({poured_g} g)"
        )
    with store.transaction():
        heat = get_heat(store, code)
        if heat["status"] != "melted":
            raise TransitionError(
                f"heat {heat['code']} is {heat['status']}; only a melted heat can be poured"
            )
        if poured_g > heat["charge_mass_g"]:
            raise ValidationError(f"poured {poured_g} g exceeds charge {heat['charge_mass_g']} g")
        store.conn.execute(
            "UPDATE heats SET status = 'poured', poured_g = ?, good_g = ?, returns_g = ? "
            "WHERE id = ?",
            (poured_g, good_g, returns_g, heat["id"]),
        )
        store.audit(who, "pour", "heat", heat["code"], f"poured={poured_g}g good={good_g}g")
    return get_heat(store, code)


def plan_charge(total_g: int, recipe_bp: dict[str, int]) -> list[dict[str, Any]]:
    """Split a target charge mass by recipe percentages (basis points summing
    to exactly 10000). Largest-remainder allocation keeps the gram total
    exact instead of drifting by rounding each line."""
    require_positive(total_g, "target charge mass")
    if not recipe_bp:
        raise ValidationError("recipe must name at least one charge kind")
    kinds = {
        specs.check_member(k, specs.CHARGE_KINDS, "charge kind"): v for k, v in recipe_bp.items()
    }
    for kind, bp in kinds.items():
        if not (0 < bp <= 10_000):
            raise ValidationError(f"recipe share for {kind} must be 0..100%, got {bp} bp")
    if sum(kinds.values()) != 10_000:
        raise ValidationError(f"recipe shares sum to {sum(kinds.values())} bp, not 10000 bp (100%)")
    exact = {k: total_g * bp for k, bp in kinds.items()}  # gram-basis-points
    grams = {k: v // 10_000 for k, v in exact.items()}
    leftover = total_g - sum(grams.values())
    by_remainder = sorted(kinds, key=lambda k: exact[k] % 10_000, reverse=True)
    for kind in by_remainder[:leftover]:
        grams[kind] += 1
    return [
        {"kind": kind, "share_bp": kinds[kind], "mass_g": grams[kind]} for kind in sorted(kinds)
    ]
