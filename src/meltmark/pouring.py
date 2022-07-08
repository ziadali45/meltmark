"""Pouring: one ladle of one heat poured into a sequence of molds.

Temperature discipline is enforced, not just recorded: when the alloy
declares a pour temperature, the initial temperature and every mold
temperature must stay inside the window in specs. Leftover metal in the
ladle becomes returns stock that later heats can charge."""

import sqlite3
from datetime import datetime
from typing import Any

from meltmark import alloys, heats, ladles, molds, specs
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_actor, clean_code, require_non_negative, require_positive

_SELECT = (
    "SELECT p.*, h.code AS heat_code, h.alloy_id, a.code AS alloy_code, "
    "a.pour_temp_c AS alloy_pour_temp_c, l.code AS ladle_code, "
    "l.capacity_g AS ladle_capacity_g FROM pours p "
    "JOIN heats h ON h.id = p.heat_id JOIN alloys a ON a.id = h.alloy_id "
    "JOIN ladles l ON l.id = p.ladle_id "
)


def check_pour_temperature(alloy: dict[str, Any], temp_c: int) -> None:
    """Refuse a temperature outside the alloy's pour window. Alloys without
    a declared pour temperature accept any plausible reading."""
    if not (0 < temp_c <= 3000):
        raise ValidationError(f"pour temperature must be 1..3000 C, got {temp_c}")
    target = alloy.get("pour_temp_c")
    if target is None:
        return
    low = target - specs.POUR_TEMP_TOLERANCE_C
    high = target + specs.POUR_TEMP_TOLERANCE_C
    if not (low <= temp_c <= high):
        raise ConflictError(
            f"pour temperature {temp_c} C is outside alloy {alloy['code']} window {low}..{high} C"
        )


def start_pour(
    store: Store,
    actor: str | None,
    code: str,
    heat_code: str,
    ladle_code: str,
    temp_c: int | None = None,
    at: str | None = None,
) -> dict[str, Any]:
    """Open a pour: heat must be melted, ladle pourable (available,
    preheated, lining left). The ladle is in_use until the pour finishes."""
    who = clean_actor(actor)
    code = clean_code(code, "pour code")
    with store.transaction():
        heat = heats.get_heat(store, heat_code)
        if heat["status"] != "melted":
            raise ConflictError(f"heat {heat['code']} is {heat['status']}; only melted heats pour")
        ladle = ladles.require_pourable(store, ladle_code)
        if temp_c is not None:
            check_pour_temperature(alloys.get_alloy(store, heat["alloy_code"]), temp_c)
        stamp = at or utc_now()
        try:
            store.conn.execute(
                "INSERT INTO pours (code, heat_id, ladle_id, initial_temp_c, started_at, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (code, heat["id"], ladle["id"], temp_c, stamp, stamp),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"pour code already exists: {code}") from exc
        store.conn.execute("UPDATE ladles SET status = 'in_use' WHERE id = ?", (ladle["id"],))
        store.audit(who, "start", "pour", code, f"heat={heat['code']} ladle={ladle['code']}")
    return get_pour(store, code)


def get_pour(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "pour code")
    row = store.one(_SELECT + "WHERE p.code = ?", (code,))
    if row is None:
        raise NotFoundError(f"pour not found: {code}")
    row["molds"] = store.rows(
        "SELECT pm.sequence, m.code AS mold_code, pm.poured_g, pm.temp_c, pm.poured_at "
        "FROM pour_molds pm JOIN molds m ON m.id = pm.mold_id "
        "WHERE pm.pour_id = ? ORDER BY pm.sequence",
        (row["id"],),
    )
    row["readings"] = store.rows(
        "SELECT r.temp_c, r.recorded_at, r.actor, m.code AS mold_code FROM pour_readings r "
        "LEFT JOIN molds m ON m.id = r.mold_id WHERE r.pour_id = ? ORDER BY r.id",
        (row["id"],),
    )
    totals = store.one(
        "SELECT COALESCE(SUM(poured_g), 0) AS poured_g, COUNT(*) AS mold_count "
        "FROM pour_molds WHERE pour_id = ?",
        (row["id"],),
    )
    assert totals is not None
    row["poured_into_molds_g"] = int(totals["poured_g"])
    row["mold_count"] = int(totals["mold_count"])
    row["ladle_remaining_g"] = row["ladle_capacity_g"] - row["poured_into_molds_g"]
    return row


def list_pours(
    store: Store, status: str | None = None, heat_code: str | None = None
) -> list[dict[str, Any]]:
    s = specs.check_member(status, specs.POUR_STATUSES, "status") if status else None
    heat = clean_code(heat_code, "heat code") if heat_code else None
    return store.rows(
        "SELECT p.*, h.code AS heat_code, l.code AS ladle_code, "
        "COALESCE(SUM(pm.poured_g), 0) AS poured_into_molds_g, COUNT(pm.mold_id) AS mold_count "
        "FROM pours p JOIN heats h ON h.id = p.heat_id JOIN ladles l ON l.id = p.ladle_id "
        "LEFT JOIN pour_molds pm ON pm.pour_id = p.id "
        "WHERE (? IS NULL OR p.status = ?) AND (? IS NULL OR h.code = ?) "
        "GROUP BY p.id ORDER BY p.code",
        (s, s, heat, heat),
    )


def add_reading(
    store: Store,
    actor: str | None,
    pour_code: str,
    temp_c: int,
    mold_code: str | None = None,
    at: str | None = None,
) -> dict[str, Any]:
    """Record a temperature reading during an open pour. Readings are judged
    against the alloy window; an out-of-window reading is refused loudly
    rather than filed as if it were acceptable."""
    who = clean_actor(actor)
    with store.transaction():
        pour = get_pour(store, pour_code)
        if pour["status"] != "open":
            raise ConflictError(f"pour {pour['code']} is {pour['status']}; readings are closed")
        check_pour_temperature(alloys.get_alloy(store, pour["alloy_code"]), temp_c)
        mold_id: int | None = None
        if mold_code:
            mold_id = molds.get_mold(store, mold_code)["id"]
        store.conn.execute(
            "INSERT INTO pour_readings (pour_id, mold_id, temp_c, recorded_at, actor) "
            "VALUES (?, ?, ?, ?, ?)",
            (pour["id"], mold_id, temp_c, at or utc_now(), who),
        )
        store.audit(who, "reading", "pour", pour["code"], f"{temp_c}C")
    return get_pour(store, pour_code)


def _moment(text: str, what: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError(f"{what} must be an ISO timestamp, got {text!r}") from exc
    if parsed.tzinfo is None:
        raise ValidationError(f"{what} must carry a timezone offset, got {text!r}")
    return parsed


def pour_mold(
    store: Store,
    actor: str | None,
    pour_code: str,
    mold_code: str,
    poured_g: int | None = None,
    temp_c: int | None = None,
    at: str | None = None,
) -> dict[str, Any]:
    """Pour the next mold in sequence. The mold must be prepared and
    allocated to this pour's heat; cumulative poured mass may exceed
    neither the ladle capacity nor the heat's charge, and timestamps must
    not run backwards along the sequence."""
    who = clean_actor(actor)
    if poured_g is not None:
        require_positive(poured_g, "poured mass")
    with store.transaction():
        pour = get_pour(store, pour_code)
        if pour["status"] != "open":
            raise ConflictError(f"pour {pour['code']} is {pour['status']}; molds are closed")
        mold = molds.get_mold(store, mold_code)
        if mold["status"] != "prepared":
            raise ConflictError(f"mold {mold['code']} is {mold['status']}, not prepared")
        if mold["heat_id"] != pour["heat_id"]:
            raise ConflictError(
                f"mold {mold['code']} is allocated to heat {mold['heat_code']}, "
                f"not {pour['heat_code']}"
            )
        if temp_c is not None:
            check_pour_temperature(alloys.get_alloy(store, pour["alloy_code"]), temp_c)
        mass = poured_g if poured_g is not None else mold["required_g"]
        if pour["poured_into_molds_g"] + mass > pour["ladle_capacity_g"]:
            raise ConflictError(
                f"pouring {mass} g would exceed ladle {pour['ladle_code']} "
                f"capacity {pour['ladle_capacity_g']} g"
            )
        heat = heats.get_heat(store, pour["heat_code"])
        already = store.one(
            "SELECT COALESCE(SUM(pm.poured_g), 0) AS g FROM pour_molds pm "
            "JOIN pours p ON p.id = pm.pour_id WHERE p.heat_id = ?",
            (pour["heat_id"],),
        )
        assert already is not None
        if int(already["g"]) + mass > heat["charge_mass_g"]:
            raise ConflictError(
                f"heat {heat['code']} charge {heat['charge_mass_g']} g cannot cover "
                f"{int(already['g']) + mass} g poured into molds"
            )
        stamp = at or utc_now()
        moment = _moment(stamp, "pour time")
        if moment < _moment(pour["started_at"], "pour start"):
            raise ValidationError("mold pour time is before the pour started")
        if pour["molds"] and moment < _moment(pour["molds"][-1]["poured_at"], "last pour"):
            raise ValidationError("mold pour times must not run backwards in sequence")
        sequence = pour["mold_count"] + 1
        store.conn.execute(
            "INSERT INTO pour_molds (pour_id, mold_id, sequence, poured_g, temp_c, poured_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (pour["id"], mold["id"], sequence, mass, temp_c, stamp),
        )
        molds.transition_mold(store, who, mold["code"], "poured", poured_g=mass)
        store.audit(who, "pour_mold", "pour", pour["code"], f"#{sequence} {mold['code']} {mass}g")
    return get_pour(store, pour_code)


def complete_pour(
    store: Store,
    actor: str | None,
    pour_code: str,
    leftover_g: int = 0,
    at: str | None = None,
) -> dict[str, Any]:
    """Finish a pour with the metal left in the ladle. Leftover becomes
    returns stock. Completing wears the ladle lining and spends its preheat."""
    who = clean_actor(actor)
    require_non_negative(leftover_g, "leftover mass")
    with store.transaction():
        pour = get_pour(store, pour_code)
        if pour["status"] != "open":
            raise ConflictError(f"pour {pour['code']} is {pour['status']}; cannot complete")
        if pour["mold_count"] == 0:
            raise ConflictError(f"pour {pour['code']} poured no molds; cancel it instead")
        if pour["poured_into_molds_g"] + leftover_g > pour["ladle_capacity_g"]:
            raise ConflictError(
                f"poured {pour['poured_into_molds_g']} g plus leftover {leftover_g} g "
                f"exceeds ladle capacity {pour['ladle_capacity_g']} g"
            )
        stamp = at or utc_now()
        if _moment(stamp, "finish time") < _moment(pour["started_at"], "pour start"):
            raise ValidationError("pour finish time is before it started")
        store.conn.execute(
            "UPDATE pours SET status = 'completed', leftover_g = ?, finished_at = ? WHERE id = ?",
            (leftover_g, stamp, pour["id"]),
        )
        ladles.record_pour_on_lining(store, pour["ladle_id"])
        store.audit(
            who,
            "complete",
            "pour",
            pour["code"],
            f"molds={pour['mold_count']} leftover={leftover_g}g",
        )
    return get_pour(store, pour_code)


def cancel_pour(store: Store, actor: str | None, pour_code: str) -> dict[str, Any]:
    """Cancel an open pour that has not poured any mold yet, freeing the ladle."""
    who = clean_actor(actor)
    with store.transaction():
        pour = get_pour(store, pour_code)
        if pour["status"] != "open":
            raise ConflictError(f"pour {pour['code']} is {pour['status']}; cannot cancel")
        if pour["mold_count"] > 0:
            raise ConflictError(f"pour {pour['code']} already poured molds; complete it instead")
        store.conn.execute(
            "UPDATE pours SET status = 'cancelled', finished_at = ? WHERE id = ?",
            (utc_now(), pour["id"]),
        )
        store.conn.execute(
            "UPDATE ladles SET status = 'available' WHERE id = ?", (pour["ladle_id"],)
        )
        store.audit(who, "cancel", "pour", pour["code"])
    return get_pour(store, pour_code)
