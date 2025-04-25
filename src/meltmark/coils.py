"""Induction coils: water-cooled copper coils, insulation tests
and repairs.

Each coil records its insulation-resistance floor and cooling
outlet-temperature ceiling. A test is judged against those
recorded limits, and the resistance trend across tests is
derived so a falling trend warns before a ground fault."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    date_or_today,
    due_after,
    overdue_entry,
    require_positive,
)


def register_coil(
    store: Store,
    actor: str | None,
    code: str,
    furnace_code: str,
    turns: int,
    rated_kw_milli: int,
    insulation_min_megaohm_milli: int = 1000,
    outlet_temp_max_c: int = 60,
    test_interval_days: int = 30,
    notes: str = "",
) -> dict[str, Any]:
    """Register one induction coil with its health limits."""
    cleaned = clean_code(code, "coil code")
    require_positive(turns, "coil turns")
    require_positive(rated_kw_milli, "rated kW milli")
    require_positive(insulation_min_megaohm_milli, "insulation floor")
    require_positive(outlet_temp_max_c, "outlet temperature ceiling")
    require_positive(test_interval_days, "test interval days")
    store.insert_audited(
        actor,
        "induction_coil",
        cleaned,
        f"furnace={furnace_code.strip()} turns={turns}",
        "induction_coils",
        {
            "code": cleaned,
            "furnace_code": clean_code(furnace_code, "furnace code"),
            "turns": turns,
            "rated_kw_milli": rated_kw_milli,
            "status": "in_service",
            "insulation_min_megaohm_milli": insulation_min_megaohm_milli,
            "outlet_temp_max_c": outlet_temp_max_c,
            "test_interval_days": test_interval_days,
            "notes": notes.strip(),
        },
        "induction coil",
    )
    return coil(store, cleaned)


def _with_tests(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "coil_tests", "coil_id", "tests", "tested_on, code")
    store.attach_children(rows, "coil_repairs", "coil_id", "repairs", "repaired_on, code")
    for row in rows:
        tests = row["tests"]
        latest = tests[-1] if tests else None
        row["test_count"] = len(tests)
        row["latest_verdict"] = latest["verdict"] if latest else None
        row["next_test_due_on"] = (
            due_after(str(latest["tested_on"]), int(row["test_interval_days"])) if latest else None
        )
        if len(tests) >= 2:
            first = int(tests[0]["insulation_megaohm_milli"])
            last = int(tests[-1]["insulation_megaohm_milli"])
            row["insulation_trend_bp"] = (last - first) * 10_000 // first if first else None
        else:
            row["insulation_trend_bp"] = None
        row["repair_count"] = len(row["repairs"])
        row["repair_cost_cents"] = sum(int(r["cost_cents"]) for r in row["repairs"])
        row["repair_downtime_minutes"] = sum(int(r["downtime_minutes"]) for r in row["repairs"])
    return rows


def coil(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM induction_coils WHERE code = ?", code, "induction coil", "coil code"
    )
    return _with_tests(store, [row])[0]


def coils(store: Store, furnace_code: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM induction_coils",
        [
            ("furnace_code = ?", furnace_code.strip() if furnace_code else None),
            specs.member_filter("status = ?", status, specs.COIL_STATUSES, "status"),
        ],
        "code",
    )
    return _with_tests(store, rows)


def judge_coil(
    row: dict[str, Any], insulation_megaohm_milli: int, outlet_temp_c: int
) -> tuple[str, list[str]]:
    """Verdict for one coil test against recorded limits."""
    flags: list[str] = []
    if insulation_megaohm_milli < int(row["insulation_min_megaohm_milli"]):
        flags.append("insulation")
    if outlet_temp_c > int(row["outlet_temp_max_c"]):
        flags.append("outlet_temperature")
    if flags:
        return "action_required", flags
    if insulation_megaohm_milli < int(row["insulation_min_megaohm_milli"]) * 2:
        return "watch", ["insulation_watch"]
    if outlet_temp_c > int(row["outlet_temp_max_c"]) - 5:
        return "watch", ["outlet_temperature_watch"]
    return "healthy", flags


def record_test(
    store: Store,
    actor: str | None,
    code: str,
    coil_code: str,
    insulation_megaohm_milli: int,
    outlet_temp_c: int = 0,
    inlet_temp_c: int = 0,
    tested_on: str | None = None,
) -> dict[str, Any]:
    """Record one insulation and cooling test; verdict derives
    from the coil's recorded limits."""
    cleaned = clean_code(code, "coil test code")
    if insulation_megaohm_milli < 0 or outlet_temp_c < 0 or inlet_temp_c < 0:
        raise ValidationError("coil measurements must not be negative")
    if inlet_temp_c and outlet_temp_c and outlet_temp_c < inlet_temp_c:
        raise ValidationError("outlet temperature is below inlet temperature")
    day = date_or_today(tested_on, "tested on")
    with store.audited(actor, "coil_test", "induction_coil", coil_code) as entry:
        row = coil(store, coil_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"coil {row['code']} is retired; tests closed")
        verdict, flags = judge_coil(row, insulation_megaohm_milli, outlet_temp_c)
        entry.detail = f"test={cleaned} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "coil_tests",
            {
                "code": cleaned,
                "coil_id": row["id"],
                "tested_on": day,
                "insulation_megaohm_milli": insulation_megaohm_milli,
                "outlet_temp_c": outlet_temp_c,
                "inlet_temp_c": inlet_temp_c,
                "verdict": verdict,
            },
            "coil test",
            cleaned,
        )
    result = coil(store, coil_code)
    result["recorded_test"] = {"code": cleaned, "verdict": verdict, "flags": flags}
    return result


def record_repair(
    store: Store,
    actor: str | None,
    code: str,
    coil_code: str,
    description: str,
    repaired_on: str | None = None,
    cost_cents: int = 0,
    downtime_minutes: int = 0,
) -> dict[str, Any]:
    """Record one coil repair with cost and downtime."""
    cleaned = clean_code(code, "coil repair code")
    if cost_cents < 0 or downtime_minutes < 0:
        raise ValidationError("repair cost and downtime must not be negative")
    day = date_or_today(repaired_on, "repaired on")
    with store.audited(actor, "coil_repair", "induction_coil", coil_code) as entry:
        row = coil(store, coil_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"coil {row['code']} is retired; repairs closed")
        entry.detail = f"repair={cleaned} cost_cents={cost_cents}"
        store.insert_audited_row(
            entry,
            "coil_repairs",
            {
                "code": cleaned,
                "coil_id": row["id"],
                "repaired_on": day,
                "description": clean_text(description, "repair description"),
                "cost_cents": cost_cents,
                "downtime_minutes": downtime_minutes,
            },
            "coil repair",
            cleaned,
        )
    return coil(store, coil_code)


def set_coil_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a coil between in_service, standby, maintenance and
    retired. A retired coil is terminal."""
    chosen = specs.check_member(status, specs.COIL_STATUSES, "status")
    with store.audited(actor, "coil_status", "induction_coil", code) as entry:
        row = coil(store, code)
        entry.code = row["code"]
        if row["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"coil {row['code']} is retired; status is final")
        entry.detail = f"status {row['status']} -> {chosen}"
        store.conn.execute(
            "UPDATE induction_coils SET status = ? WHERE id = ?", (chosen, row["id"])
        )
    return coil(store, code)


def coil_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Coils by status, action verdicts, overdue tests, falling
    insulation trends and repair totals."""
    day = as_of_date(as_of)
    rows = coils(store)
    action = [
        {"code": row["code"], "furnace_code": row["furnace_code"]}
        for row in rows
        if row["latest_verdict"] == "action_required" and row["status"] != "retired"
    ]
    overdue = [
        overdue_entry(str(row["code"]), row["next_test_due_on"], day)
        for row in rows
        if row["status"] == "in_service"
        and (row["next_test_due_on"] is None or str(row["next_test_due_on"]) < day.isoformat())
    ]
    falling = [
        {"code": row["code"], "insulation_trend_bp": row["insulation_trend_bp"]}
        for row in rows
        if row["insulation_trend_bp"] is not None and int(row["insulation_trend_bp"]) < -5000
    ]
    return {
        "as_of": day.isoformat(),
        "coils": len(rows),
        "in_service": sum(1 for row in rows if row["status"] == "in_service"),
        "action_required": action,
        "overdue_tests": overdue,
        "falling_insulation": falling,
        "repair_cost_cents": sum(int(row["repair_cost_cents"]) for row in rows),
        "repair_downtime_minutes": sum(int(row["repair_downtime_minutes"]) for row in rows),
    }
