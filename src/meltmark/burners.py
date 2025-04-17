"""Burners and gas trains: combustion equipment on holding and
heat-treatment furnaces.

A flue-gas reading derives excess air from measured oxygen with
the standard relation excess air = O2 / (21 - O2), and is judged
against the burner's recorded oxygen window and carbon-monoxide
ceiling. Carbon monoxide past the ceiling is unsafe regardless of
oxygen, because it means incomplete combustion. Flame-safeguard
safety tests run on the interval recorded per burner, and the
report surfaces overdue tests and failed safeguards together."""

from datetime import date, timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, require_positive


def excess_air_bp(oxygen_bp: int) -> int:
    """Excess air in basis points from flue oxygen in basis
    points: O2 / (21% - O2). Oxygen at or above 21% cannot come
    from combustion and is refused by the caller."""
    return oxygen_bp * 10_000 // (2100 - oxygen_bp)


def judge_flue(burner: dict[str, Any], oxygen_bp: int, co_ppm: int) -> tuple[int, str, list[str]]:
    """Excess air, verdict and flags for one flue reading against
    the burner's recorded window and CO ceiling."""
    excess = excess_air_bp(oxygen_bp)
    flags: list[str] = []
    if co_ppm > int(burner["co_max_ppm"]):
        flags.append("carbon_monoxide")
        return excess, "unsafe", flags
    if oxygen_bp < int(burner["oxygen_min_bp"]):
        flags.append("oxygen_low")
        return excess, "inefficient", flags
    if oxygen_bp > int(burner["oxygen_max_bp"]):
        flags.append("oxygen_high")
        return excess, "inefficient", flags
    if co_ppm * 2 >= int(burner["co_max_ppm"]):
        flags.append("carbon_monoxide_watch")
        return excess, "watch", flags
    if (
        oxygen_bp < int(burner["oxygen_min_bp"]) + 50
        or oxygen_bp > int(burner["oxygen_max_bp"]) - 50
    ):
        flags.append("oxygen_edge")
        return excess, "watch", flags
    return excess, "efficient", flags


def create_burner(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    rated_kw_milli: int,
    furnace_code: str = "",
    oxygen_min_bp: int = 100,
    oxygen_max_bp: int = 400,
    co_max_ppm: int = 100,
    safety_test_interval_days: int = 90,
    notes: str = "",
) -> dict[str, Any]:
    """Register one burner with its combustion window."""
    cleaned = clean_code(code, "burner code")
    chosen = specs.check_member(kind, specs.BURNER_KINDS, "burner kind")
    require_positive(rated_kw_milli, "rated kW milli")
    if not 0 <= oxygen_min_bp < oxygen_max_bp < 2100:
        raise ValidationError(
            f"oxygen window must satisfy 0 <= min < max < 2100 bp, "
            f"got {oxygen_min_bp}..{oxygen_max_bp}"
        )
    require_positive(co_max_ppm, "CO ceiling ppm")
    require_positive(safety_test_interval_days, "safety test interval days")
    store.insert_audited(
        actor,
        "burner",
        cleaned,
        f"kind={chosen} furnace={furnace_code.strip()}",
        "burners",
        {
            "code": cleaned,
            "name": clean_text(name, "burner name"),
            "kind": chosen,
            "furnace_code": furnace_code.strip(),
            "rated_kw_milli": rated_kw_milli,
            "status": "standby",
            "oxygen_min_bp": oxygen_min_bp,
            "oxygen_max_bp": oxygen_max_bp,
            "co_max_ppm": co_max_ppm,
            "safety_test_interval_days": safety_test_interval_days,
            "notes": notes.strip(),
        },
        "burner",
    )
    return get_burner(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "flue_readings", "burner_id", "flue_readings", "read_on, code")
    store.attach_children(
        rows, "burner_safety_tests", "burner_id", "safety_tests", "tested_on, code"
    )
    for row in rows:
        readings = row["flue_readings"]
        latest = readings[-1] if readings else None
        row["flue_reading_count"] = len(readings)
        row["latest_verdict"] = latest["verdict"] if latest else None
        row["latest_excess_air_bp"] = latest["excess_air_bp"] if latest else None
        tests = row["safety_tests"]
        row["safety_test_count"] = len(tests)
        row["failed_safety_tests"] = [t for t in tests if t["result"] == "fail"]
        row["next_safety_due_on"] = min(str(t["next_due_on"]) for t in tests) if tests else None
    return rows


def get_burner(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM burners WHERE code = ?", code, "burner", "burner code")
    return _decorate(store, [row])[0]


def list_burners(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM burners",
        [
            specs.member_filter("kind = ?", kind, specs.BURNER_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.BURNER_STATUSES, "status"),
        ],
        "code",
    )
    return _decorate(store, rows)


def record_flue_reading(
    store: Store,
    actor: str | None,
    code: str,
    burner_code: str,
    oxygen_bp: int,
    co_ppm: int = 0,
    flue_temp_c: int = 0,
    read_on: str | None = None,
) -> dict[str, Any]:
    """Record one flue-gas reading; excess air and verdict are
    derived from oxygen, CO and the burner's recorded window."""
    cleaned = clean_code(code, "flue reading code")
    if not 0 <= oxygen_bp < 2100:
        raise ValidationError(f"oxygen must be 0..2099 bp, got {oxygen_bp}")
    if co_ppm < 0 or flue_temp_c < 0:
        raise ValidationError("CO and flue temperature must not be negative")
    day = date_or_today(read_on, "read on")
    with store.audited(actor, "flue_reading", "burner", burner_code) as entry:
        burner = get_burner(store, burner_code)
        entry.code = burner["code"]
        if burner["status"] == "retired":
            raise ConflictError(f"burner {burner['code']} is retired; readings closed")
        excess, verdict, flags = judge_flue(burner, oxygen_bp, co_ppm)
        entry.detail = f"reading={cleaned} excess_air_bp={excess} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "flue_readings",
            {
                "code": cleaned,
                "burner_id": burner["id"],
                "read_on": day,
                "oxygen_bp": oxygen_bp,
                "co_ppm": co_ppm,
                "flue_temp_c": flue_temp_c,
                "excess_air_bp": excess,
                "verdict": verdict,
            },
            "flue reading",
            cleaned,
        )
    result = get_burner(store, burner_code)
    result["recorded_reading"] = {"code": cleaned, "verdict": verdict, "flags": flags}
    return result


def record_safety_test(
    store: Store,
    actor: str | None,
    code: str,
    burner_code: str,
    kind: str,
    result: str,
    tested_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one flame-safeguard test; the next due date derives
    from the burner's recorded test interval."""
    cleaned = clean_code(code, "safety test code")
    chosen = specs.check_member(kind, specs.SAFETY_TEST_KINDS, "safety test kind")
    outcome = specs.check_member(result, specs.SAFETY_TEST_RESULTS, "safety test result")
    day = date_or_today(tested_on, "tested on")
    with store.audited(actor, "burner_safety_test", "burner", burner_code) as entry:
        burner = get_burner(store, burner_code)
        entry.code = burner["code"]
        if burner["status"] == "retired":
            raise ConflictError(f"burner {burner['code']} is retired; tests closed")
        next_due = (
            date.fromisoformat(day) + timedelta(days=int(burner["safety_test_interval_days"]))
        ).isoformat()
        entry.detail = f"test={cleaned} kind={chosen} result={outcome}"
        store.insert_audited_row(
            entry,
            "burner_safety_tests",
            {
                "code": cleaned,
                "burner_id": burner["id"],
                "kind": chosen,
                "tested_on": day,
                "result": outcome,
                "next_due_on": next_due,
                "notes": notes.strip(),
            },
            "burner safety test",
            cleaned,
        )
    return get_burner(store, burner_code)


def set_burner_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a burner between firing, standby, maintenance and
    retired. A burner with a failed safeguard test may not return
    to firing until a later test of the same kind passes."""
    chosen = specs.check_member(status, specs.BURNER_STATUSES, "status")
    with store.audited(actor, "burner_status", "burner", code) as entry:
        burner = get_burner(store, code)
        entry.code = burner["code"]
        if burner["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"burner {burner['code']} is retired; status is final")
        if chosen == "firing":
            latest: dict[str, str] = {}
            for test in burner["safety_tests"]:
                latest[str(test["kind"])] = str(test["result"])
            failed = sorted(kind for kind, result in latest.items() if result == "fail")
            if failed:
                raise ConflictError(
                    f"burner {burner['code']} has failed safeguard tests {failed}; it may not fire"
                )
        entry.detail = f"status {burner['status']} -> {chosen}"
        store.conn.execute("UPDATE burners SET status = ? WHERE id = ?", (chosen, burner["id"]))
    return get_burner(store, code)


def burner_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Burners by status, unsafe or inefficient latest flue
    verdicts, overdue safeguard tests and failed safeguards."""
    day = as_of_date(as_of)
    burners = list_burners(store)
    flagged = [
        {"code": row["code"], "latest_verdict": row["latest_verdict"]}
        for row in burners
        if row["latest_verdict"] in ("unsafe", "inefficient") and row["status"] != "retired"
    ]
    overdue = [
        {
            "code": row["code"],
            "next_safety_due_on": row["next_safety_due_on"],
            "days_overdue": (
                (day - date.fromisoformat(str(row["next_safety_due_on"]))).days
                if row["next_safety_due_on"]
                else None
            ),
        }
        for row in burners
        if row["status"] != "retired"
        and (row["next_safety_due_on"] is None or str(row["next_safety_due_on"]) < day.isoformat())
    ]
    failed = [
        {"code": row["code"], "failed_kinds": [t["kind"] for t in row["failed_safety_tests"]]}
        for row in burners
        if row["failed_safety_tests"] and row["status"] != "retired"
    ]
    return {
        "as_of": day.isoformat(),
        "burners": len(burners),
        "firing": sum(1 for row in burners if row["status"] == "firing"),
        "flagged_flue": flagged,
        "overdue_safety_tests": overdue,
        "failed_safeguards": failed,
    }
