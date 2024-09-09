"""Melt treatments and fade: inoculation that is poured too late
does not inoculate.

Each treatment records when it was added and how long its effect
lasts. The fade check compares a planned pour moment against the
latest treatment of each kind on the heat and names treatments
already faded, so the pour can be re-treated or held.
"""

from datetime import timedelta
from typing import Any

from meltmark import heats, specs
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_moment, require_positive


def record_treatment(
    store: Store,
    actor: str | None,
    code: str,
    heat_code: str,
    kind: str,
    agent: str,
    addition_g: int,
    treated_at: str,
    fade_minutes: int,
    ladle: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "treatment code")
    kind = specs.check_member(kind, specs.MELT_TREATMENT_KINDS, "treatment kind")
    require_positive(addition_g, "addition")
    require_positive(fade_minutes, "fade minutes")
    moment = parse_moment(treated_at, "treated at")
    with store.audited(actor, "record", "melt_treatment", code) as entry:
        heat = heats.get_heat(store, heat_code)
        entry.detail = f"{heat['code']} {kind} {agent.strip()}"
        store.insert_unique(
            "INSERT INTO melt_treatments (code, heat_id, kind, agent, "
            "addition_g, treated_at, fade_minutes, ladle, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                heat["id"],
                kind,
                clean_text(agent, "agent"),
                addition_g,
                moment.isoformat(),
                fade_minutes,
                ladle.strip(),
                entry.actor,
                utc_now(),
            ),
            "melt treatment",
            code,
        )
    return get_treatment(store, code)


def get_treatment(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT t.*, h.code AS heat_code FROM melt_treatments t "
        "JOIN heats h ON h.id = t.heat_id WHERE t.code = ?",
        code,
        "melt treatment",
        "treatment code",
    )


def fade_check(store: Store, heat_code: str, pour_at: str) -> dict[str, Any]:
    """Latest treatment per kind judged at the planned pour moment."""
    heat = heats.get_heat(store, heat_code)
    pour = parse_moment(pour_at, "pour at")
    rows = store.rows(
        "SELECT * FROM melt_treatments WHERE heat_id = ? ORDER BY treated_at, code",
        (heat["id"],),
    )
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:
        latest[str(row["kind"])] = row
    checks = []
    faded = []
    for kind in sorted(latest):
        row = latest[kind]
        treated = parse_moment(str(row["treated_at"]), "treated at")
        expires = treated + timedelta(minutes=int(row["fade_minutes"]))
        remaining = int((expires - pour).total_seconds() // 60)
        checks.append(
            {
                "kind": kind,
                "treatment_code": row["code"],
                "agent": row["agent"],
                "treated_at": row["treated_at"],
                "fade_expires_at": expires.isoformat(),
                "minutes_remaining_at_pour": remaining,
                "faded": remaining < 0,
            }
        )
        if remaining < 0:
            faded.append(kind)
    return {
        "heat_code": heat["code"],
        "pour_at": pour.isoformat(),
        "treatments": checks,
        "faded_kinds": faded,
        "untreated_kinds": [kind for kind in specs.MELT_TREATMENT_KINDS if kind not in latest],
    }
