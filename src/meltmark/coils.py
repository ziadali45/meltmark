"""Induction coils: water-cooled copper coils, insulation tests
and repairs.

Each coil records its insulation-resistance floor and cooling
outlet-temperature ceiling. A test is judged against those
recorded limits, and the resistance trend across tests is
derived so a falling trend warns before a ground fault."""

from typing import Any

from meltmark import specs
from meltmark.store import Rows, Store
from meltmark.units import clean_code, due_after, require_positive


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
