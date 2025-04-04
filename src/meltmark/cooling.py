"""Cooling water systems: towers and closed loops serving furnace
coils, quench tanks and hydraulic power units.

Each system records its own chemistry limits. A water test derives
cycles of concentration from circulating over makeup conductivity
and is judged against those recorded limits, so a verdict never
rests on a hand-stated ratio. Treatments (biocide, inhibitor,
blowdown and the rest) are recorded with quantity and cost, and
the report ties overdue tests, action verdicts and treatment
spend together per system."""

from datetime import date, timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, require_positive


def create_system(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    volume_litres: int,
    serves: str = "",
    flow_litres_min: int = 0,
    ph_min_milli: int = 7000,
    ph_max_milli: int = 9000,
    conductivity_max_us: int = 2500,
    hardness_max_mg_l: int = 300,
    cycles_max_milli: int = 4000,
    test_interval_days: int = 7,
    notes: str = "",
) -> dict[str, Any]:
    """Register one cooling system with its chemistry limits."""
    cleaned = clean_code(code, "cooling system code")
    chosen = specs.check_member(kind, specs.COOLING_SYSTEM_KINDS, "cooling system kind")
    require_positive(volume_litres, "volume litres")
    if flow_litres_min < 0:
        raise ValidationError(f"flow must not be negative, got {flow_litres_min}")
    if not 0 < ph_min_milli < ph_max_milli <= 14_000:
        raise ValidationError(
            f"pH window must satisfy 0 < min < max <= 14000 milli, "
            f"got {ph_min_milli}..{ph_max_milli}"
        )
    require_positive(conductivity_max_us, "conductivity limit")
    require_positive(hardness_max_mg_l, "hardness limit")
    if cycles_max_milli < 1000:
        raise ValidationError(f"cycles limit must be at least 1000 milli, got {cycles_max_milli}")
    require_positive(test_interval_days, "test interval days")
    store.insert_audited(
        actor,
        "cooling_system",
        cleaned,
        f"kind={chosen} volume_litres={volume_litres}",
        "cooling_systems",
        {
            "code": cleaned,
            "name": clean_text(name, "system name"),
            "kind": chosen,
            "serves": serves.strip(),
            "volume_litres": volume_litres,
            "flow_litres_min": flow_litres_min,
            "status": "active",
            "ph_min_milli": ph_min_milli,
            "ph_max_milli": ph_max_milli,
            "conductivity_max_us": conductivity_max_us,
            "hardness_max_mg_l": hardness_max_mg_l,
            "cycles_max_milli": cycles_max_milli,
            "test_interval_days": test_interval_days,
            "notes": notes.strip(),
        },
        "cooling system",
    )
    return get_system(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "water_tests", "system_id", "tests", "tested_on, code")
    store.attach_children(rows, "water_treatments", "system_id", "treatments", "treated_on, code")
    for row in rows:
        tests = row["tests"]
        latest = tests[-1] if tests else None
        row["test_count"] = len(tests)
        row["latest_verdict"] = latest["verdict"] if latest else None
        row["latest_tested_on"] = latest["tested_on"] if latest else None
        row["next_test_due_on"] = (
            (
                date.fromisoformat(str(latest["tested_on"]))
                + timedelta(days=int(row["test_interval_days"]))
            ).isoformat()
            if latest
            else None
        )
        row["treatment_count"] = len(row["treatments"])
        row["treatment_cost_cents"] = sum(int(t["cost_cents"]) for t in row["treatments"])
    return rows


def get_system(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM cooling_systems WHERE code = ?",
        code,
        "cooling system",
        "cooling system code",
    )
    return _decorate(store, [row])[0]


def list_systems(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM cooling_systems",
        [
            specs.member_filter("kind = ?", kind, specs.COOLING_SYSTEM_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.COOLING_SYSTEM_STATUSES, "status"),
        ],
        "code",
    )
    return _decorate(store, rows)


def judge_test(
    system: dict[str, Any],
    ph_milli: int,
    conductivity_us: int,
    makeup_conductivity_us: int,
    hardness_mg_l: int,
) -> tuple[int, str, list[str]]:
    """Cycles of concentration and verdict for one test against the
    system's recorded limits. A measure past its limit is action;
    within ten percent of a limit (or half a pH unit of the window
    edge) is watch, so drift is visible before it breaches."""
    cycles_milli = conductivity_us * 1000 // makeup_conductivity_us
    breaches: list[str] = []
    watches: list[str] = []
    if ph_milli < int(system["ph_min_milli"]) or ph_milli > int(system["ph_max_milli"]):
        breaches.append("ph")
    elif (
        ph_milli < int(system["ph_min_milli"]) + 500 or ph_milli > int(system["ph_max_milli"]) - 500
    ):
        watches.append("ph")
    for name, value, limit in (
        ("conductivity", conductivity_us, int(system["conductivity_max_us"])),
        ("hardness", hardness_mg_l, int(system["hardness_max_mg_l"])),
        ("cycles", cycles_milli, int(system["cycles_max_milli"])),
    ):
        if value > limit:
            breaches.append(name)
        elif value * 10 >= limit * 9:
            watches.append(name)
    verdict = "action_required" if breaches else "watch" if watches else "within"
    return cycles_milli, verdict, breaches + watches


def record_test(
    store: Store,
    actor: str | None,
    code: str,
    system_code: str,
    ph_milli: int,
    conductivity_us: int,
    makeup_conductivity_us: int,
    hardness_mg_l: int,
    tested_on: str | None = None,
    chlorine_milli_mg_l: int = 0,
) -> dict[str, Any]:
    """Record one chemistry test; cycles and verdict are derived
    from the measured values and the system's recorded limits."""
    cleaned = clean_code(code, "water test code")
    if not 0 <= ph_milli <= 14_000:
        raise ValidationError(f"pH must be 0..14000 milli, got {ph_milli}")
    require_positive(conductivity_us, "conductivity")
    require_positive(makeup_conductivity_us, "makeup conductivity")
    if hardness_mg_l < 0 or chlorine_milli_mg_l < 0:
        raise ValidationError("hardness and chlorine must not be negative")
    day = date_or_today(tested_on, "tested on")
    with store.audited(actor, "water_test", "cooling_system", system_code) as entry:
        system = get_system(store, system_code)
        entry.code = system["code"]
        if system["status"] == "retired":
            raise ConflictError(f"cooling system {system['code']} is retired; tests are closed")
        cycles_milli, verdict, flags = judge_test(
            system, ph_milli, conductivity_us, makeup_conductivity_us, hardness_mg_l
        )
        entry.detail = f"test={cleaned} cycles_milli={cycles_milli} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "water_tests",
            {
                "code": cleaned,
                "system_id": system["id"],
                "tested_on": day,
                "ph_milli": ph_milli,
                "conductivity_us": conductivity_us,
                "makeup_conductivity_us": makeup_conductivity_us,
                "hardness_mg_l": hardness_mg_l,
                "chlorine_milli_mg_l": chlorine_milli_mg_l,
                "verdict": verdict,
                "cycles_milli": cycles_milli,
            },
            "water test",
            cleaned,
        )
    result = get_system(store, system_code)
    result["recorded_test"] = {"code": cleaned, "verdict": verdict, "flags": flags}
    return result


def set_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a system between active, standby, maintenance and
    retired. A retired system is terminal."""
    chosen = specs.check_member(status, specs.COOLING_SYSTEM_STATUSES, "status")
    with store.audited(actor, "cooling_status", "cooling_system", code) as entry:
        system = get_system(store, code)
        entry.code = system["code"]
        if system["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"cooling system {system['code']} is retired; status is final")
        entry.detail = f"status {system['status']} -> {chosen}"
        store.conn.execute(
            "UPDATE cooling_systems SET status = ? WHERE id = ?", (chosen, system["id"])
        )
    return get_system(store, code)


def record_treatment(
    store: Store,
    actor: str | None,
    code: str,
    system_code: str,
    kind: str,
    treated_on: str | None = None,
    quantity_milli: int = 0,
    unit: str = "",
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Record one treatment dose or blowdown with quantity and cost."""
    cleaned = clean_code(code, "water treatment code")
    chosen = specs.check_member(kind, specs.WATER_TREATMENT_KINDS, "treatment kind")
    if quantity_milli < 0 or cost_cents < 0:
        raise ValidationError("treatment quantity and cost must not be negative")
    day = date_or_today(treated_on, "treated on")
    with store.audited(actor, "water_treatment", "cooling_system", system_code) as entry:
        system = get_system(store, system_code)
        entry.code = system["code"]
        if system["status"] == "retired":
            raise ConflictError(
                f"cooling system {system['code']} is retired; treatments are closed"
            )
        entry.detail = f"treatment={cleaned} kind={chosen} cost_cents={cost_cents}"
        store.insert_audited_row(
            entry,
            "water_treatments",
            {
                "code": cleaned,
                "system_id": system["id"],
                "kind": chosen,
                "treated_on": day,
                "quantity_milli": quantity_milli,
                "unit": unit.strip(),
                "cost_cents": cost_cents,
                "notes": notes.strip(),
            },
            "water treatment",
            cleaned,
        )
    return get_system(store, system_code)


def cooling_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Systems by status, overdue chemistry tests, action verdicts
    still latest on their system, and treatment spend by kind."""
    day = as_of_date(as_of)
    systems = list_systems(store)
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
        for row in systems
        if row["status"] == "active"
        and (row["next_test_due_on"] is None or str(row["next_test_due_on"]) < day.isoformat())
    ]
    action = [
        {"code": row["code"], "latest_tested_on": row["latest_tested_on"]}
        for row in systems
        if row["latest_verdict"] == "action_required" and row["status"] != "retired"
    ]
    spend = store.rows(
        "SELECT kind, COUNT(*) AS treatments, SUM(cost_cents) AS cost_cents "
        "FROM water_treatments GROUP BY kind ORDER BY cost_cents DESC, kind"
    )
    return {
        "as_of": day.isoformat(),
        "systems": len(systems),
        "active": sum(1 for row in systems if row["status"] == "active"),
        "overdue_tests": overdue,
        "action_required": action,
        "treatment_spend": spend,
        "treatment_cost_cents": sum(int(row["treatment_cost_cents"]) for row in systems),
    }
