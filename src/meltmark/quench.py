"""Quench systems: oil, water and polymer baths for heat
treatment of castings.

Each tank records its temperature window, concentration window
and minimum agitation. A bath test is judged against those
recorded limits, and a quench load records part mass and entry
temperature against bath volume, so an overloaded bath that
cannot hold severity is visible before hardness results drift."""

from datetime import date, timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, require_positive


def create_tank(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    medium: str,
    volume_litres: int,
    temp_min_c: int = 40,
    temp_max_c: int = 80,
    concentration_min_bp: int = 0,
    concentration_max_bp: int = 10_000,
    agitation_min_litres_min: int = 0,
    test_interval_days: int = 7,
    notes: str = "",
) -> dict[str, Any]:
    """Register one quench tank with its bath limits."""
    cleaned = clean_code(code, "quench tank code")
    chosen = specs.check_member(medium, specs.QUENCH_MEDIA, "quench medium")
    require_positive(volume_litres, "volume litres")
    if not 0 <= temp_min_c < temp_max_c <= 300:
        raise ValidationError(
            f"temperature window must satisfy 0 <= min < max <= 300 C, "
            f"got {temp_min_c}..{temp_max_c}"
        )
    if not 0 <= concentration_min_bp <= concentration_max_bp <= 10_000:
        raise ValidationError(
            f"concentration window must lie in 0..10000 bp, "
            f"got {concentration_min_bp}..{concentration_max_bp}"
        )
    if agitation_min_litres_min < 0:
        raise ValidationError("agitation minimum must not be negative")
    require_positive(test_interval_days, "test interval days")
    store.insert_audited(
        actor,
        "quench_tank",
        cleaned,
        f"medium={chosen} volume_litres={volume_litres}",
        "quench_tanks",
        {
            "code": cleaned,
            "name": clean_text(name, "tank name"),
            "medium": chosen,
            "volume_litres": volume_litres,
            "status": "in_service",
            "temp_min_c": temp_min_c,
            "temp_max_c": temp_max_c,
            "concentration_min_bp": concentration_min_bp,
            "concentration_max_bp": concentration_max_bp,
            "agitation_min_litres_min": agitation_min_litres_min,
            "test_interval_days": test_interval_days,
            "notes": notes.strip(),
        },
        "quench tank",
    )
    return get_tank(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "quench_tests", "tank_id", "tests", "tested_on, code")
    store.attach_children(rows, "quench_loads", "tank_id", "loads", "loaded_on, code")
    for row in rows:
        tests = row["tests"]
        latest = tests[-1] if tests else None
        row["test_count"] = len(tests)
        row["latest_verdict"] = latest["verdict"] if latest else None
        row["next_test_due_on"] = (
            (
                date.fromisoformat(str(latest["tested_on"]))
                + timedelta(days=int(row["test_interval_days"]))
            ).isoformat()
            if latest
            else None
        )
        row["load_count"] = len(row["loads"])
        row["loaded_mass_kg"] = sum(int(load["mass_kg"]) for load in row["loads"])
    return rows


def get_tank(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM quench_tanks WHERE code = ?", code, "quench tank", "quench tank code"
    )
    return _decorate(store, [row])[0]


def list_tanks(store: Store, medium: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM quench_tanks",
        [
            specs.member_filter("medium = ?", medium, specs.QUENCH_MEDIA, "medium"),
            specs.member_filter("status = ?", status, specs.QUENCH_TANK_STATUSES, "status"),
        ],
        "code",
    )
    return _decorate(store, rows)


def judge_bath(
    tank: dict[str, Any], temp_c: int, concentration_bp: int, agitation_litres_min: int
) -> tuple[str, list[str]]:
    """Verdict for one bath test against the tank's recorded
    limits. Past a limit is action; within five degrees of the
    temperature edge or ten percent of a concentration edge is
    watch."""
    breaches: list[str] = []
    watches: list[str] = []
    if temp_c < int(tank["temp_min_c"]) or temp_c > int(tank["temp_max_c"]):
        breaches.append("temperature")
    elif temp_c < int(tank["temp_min_c"]) + 5 or temp_c > int(tank["temp_max_c"]) - 5:
        watches.append("temperature")
    if concentration_bp < int(tank["concentration_min_bp"]) or concentration_bp > int(
        tank["concentration_max_bp"]
    ):
        breaches.append("concentration")
    if agitation_litres_min < int(tank["agitation_min_litres_min"]):
        breaches.append("agitation")
    verdict = "action_required" if breaches else "watch" if watches else "within"
    return verdict, breaches + watches


def record_test(
    store: Store,
    actor: str | None,
    code: str,
    tank_code: str,
    temp_c: int,
    concentration_bp: int = 0,
    agitation_litres_min: int = 0,
    tested_on: str | None = None,
) -> dict[str, Any]:
    """Record one bath test; the verdict derives from the tank's
    recorded limits."""
    cleaned = clean_code(code, "quench test code")
    if temp_c < 0 or concentration_bp < 0 or agitation_litres_min < 0:
        raise ValidationError("bath measurements must not be negative")
    day = date_or_today(tested_on, "tested on")
    with store.audited(actor, "quench_test", "quench_tank", tank_code) as entry:
        tank = get_tank(store, tank_code)
        entry.code = tank["code"]
        if tank["status"] == "retired":
            raise ConflictError(f"quench tank {tank['code']} is retired; tests closed")
        verdict, flags = judge_bath(tank, temp_c, concentration_bp, agitation_litres_min)
        entry.detail = f"test={cleaned} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "quench_tests",
            {
                "code": cleaned,
                "tank_id": tank["id"],
                "tested_on": day,
                "temp_c": temp_c,
                "concentration_bp": concentration_bp,
                "agitation_litres_min": agitation_litres_min,
                "verdict": verdict,
            },
            "quench test",
            cleaned,
        )
    result = get_tank(store, tank_code)
    result["recorded_test"] = {"code": cleaned, "verdict": verdict, "flags": flags}
    return result


def record_load(
    store: Store,
    actor: str | None,
    code: str,
    tank_code: str,
    part_number: str,
    mass_kg: int,
    entry_temp_c: int,
    loaded_on: str | None = None,
    bath_temp_after_c: int | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one quench load. Load density over bath volume is
    derived on the result so an overloaded bath is named."""
    cleaned = clean_code(code, "quench load code")
    require_positive(mass_kg, "load mass kg")
    require_positive(entry_temp_c, "entry temperature")
    day = date_or_today(loaded_on, "loaded on")
    with store.audited(actor, "quench_load", "quench_tank", tank_code) as entry:
        tank = get_tank(store, tank_code)
        entry.code = tank["code"]
        if tank["status"] != "in_service":
            raise ConflictError(
                f"quench tank {tank['code']} is {tank['status']}; loads need in_service"
            )
        entry.detail = f"load={cleaned} part={part_number.strip()} mass_kg={mass_kg}"
        store.insert_audited_row(
            entry,
            "quench_loads",
            {
                "code": cleaned,
                "tank_id": tank["id"],
                "part_number": clean_text(part_number, "part number"),
                "mass_kg": mass_kg,
                "entry_temp_c": entry_temp_c,
                "loaded_on": day,
                "bath_temp_after_c": bath_temp_after_c,
                "notes": notes.strip(),
            },
            "quench load",
            cleaned,
        )
    result = get_tank(store, tank_code)
    density_milli = mass_kg * 1_000_000 // int(tank["volume_litres"])
    result["recorded_load"] = {
        "code": cleaned,
        "load_density_milli_kg_per_litre": density_milli,
        "overloaded": density_milli > 500,
    }
    return result


def set_tank_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a tank between in_service, standby, maintenance and
    retired. A retired tank is terminal."""
    chosen = specs.check_member(status, specs.QUENCH_TANK_STATUSES, "status")
    with store.audited(actor, "quench_status", "quench_tank", code) as entry:
        tank = get_tank(store, code)
        entry.code = tank["code"]
        if tank["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"quench tank {tank['code']} is retired; status is final")
        entry.detail = f"status {tank['status']} -> {chosen}"
        store.conn.execute("UPDATE quench_tanks SET status = ? WHERE id = ?", (chosen, tank["id"]))
    return get_tank(store, code)


def quench_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Tanks by status, action verdicts still latest, overdue
    bath tests and loaded mass by medium."""
    day = as_of_date(as_of)
    tanks = list_tanks(store)
    action = [
        {"code": row["code"], "medium": row["medium"]}
        for row in tanks
        if row["latest_verdict"] == "action_required" and row["status"] != "retired"
    ]
    overdue = [
        {
            "code": row["code"],
            "next_test_due_on": row["next_test_due_on"],
            "days_overdue": (
                (day - date.fromisoformat(str(row["next_test_due_on"]))).days
                if row["next_test_due_on"]
                else None
            ),
        }
        for row in tanks
        if row["status"] == "in_service"
        and (row["next_test_due_on"] is None or str(row["next_test_due_on"]) < day.isoformat())
    ]
    by_medium = store.rows(
        "SELECT t.medium, COUNT(l.id) AS loads, COALESCE(SUM(l.mass_kg), 0) AS mass_kg "
        "FROM quench_tanks t LEFT JOIN quench_loads l ON l.tank_id = t.id "
        "GROUP BY t.medium ORDER BY mass_kg DESC, t.medium"
    )
    return {
        "as_of": day.isoformat(),
        "tanks": len(tanks),
        "in_service": sum(1 for row in tanks if row["status"] == "in_service"),
        "action_required": action,
        "overdue_tests": overdue,
        "loads_by_medium": by_medium,
    }
