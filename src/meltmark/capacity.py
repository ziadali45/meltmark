"""Capacity simulation: routings state minutes per casting by
resource kind, calendars state hours, working days and efficiency,
and a scenario is a named demand set over a horizon. Evaluating a
scenario snapshots required against available minutes per resource,
names the bottleneck and states overload in minutes. Demand for a
part with no routing is reported as unrouted, never assumed free.
Scenarios clone with a demand scale so what-if questions keep their
own numbers."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from meltmark.units import (
    clean_code,
    clean_text,
    parse_date,
    require_non_negative,
    require_positive,
)


def set_resource(
    store: Store,
    actor: str | None,
    code: str,
    resource_kind: str,
    hours_per_day: int,
    days_per_week: int,
    asset_code: str = "",
    efficiency_bp: int = 10_000,
) -> dict[str, Any]:
    kind = specs.check_member(resource_kind, specs.RESOURCE_KINDS, "resource kind")
    if not 1 <= hours_per_day <= 24:
        raise ValidationError(f"hours per day must be 1..24, got {hours_per_day}")
    if not 1 <= days_per_week <= 7:
        raise ValidationError(f"days per week must be 1..7, got {days_per_week}")
    if not 1 <= efficiency_bp <= 10_000:
        raise ValidationError(f"efficiency must be 1..10000 bp, got {efficiency_bp}")
    cleaned = clean_code(code, "resource code")
    store.insert_audited(
        actor,
        "capacity_resource",
        cleaned,
        f"kind={kind} hours={hours_per_day} days={days_per_week}",
        "capacity_resources",
        {
            "code": cleaned,
            "resource_kind": kind,
            "asset_code": asset_code.strip(),
            "hours_per_day": hours_per_day,
            "days_per_week": days_per_week,
            "efficiency_bp": efficiency_bp,
        },
        "capacity resource",
    )
    return get_resource(store, cleaned)


def get_resource(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM capacity_resources WHERE code = ?", code, "capacity resource",
        "resource code",
    )  # fmt: skip


def list_resources(store: Store, resource_kind: str | None = None) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM capacity_resources",
        [specs.member_filter("resource_kind = ?", resource_kind, specs.RESOURCE_KINDS, "kind")],
        "resource_kind, code",
    )


def set_routing(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    resource_kind: str,
    minutes_per_casting: int,
    setup_minutes: int = 0,
) -> dict[str, Any]:
    part = clean_text(part_number, "part number")
    kind = specs.check_member(resource_kind, specs.RESOURCE_KINDS, "resource kind")
    require_positive(minutes_per_casting, "minutes per casting")
    require_non_negative(setup_minutes, "setup minutes")
    cleaned = clean_code(code, "routing code")
    with store.audited(actor, "set_routing", "part_routing", cleaned) as entry:
        entry.detail = f"part={part} kind={kind} minutes={minutes_per_casting}"
        existing = store.one(
            "SELECT id FROM part_routings WHERE part_number = ? AND resource_kind = ?",
            (part, kind),
        )
        if existing is not None:
            store.conn.execute(
                "UPDATE part_routings SET code = ?, minutes_per_casting = ?, "
                "setup_minutes = ? WHERE id = ?",
                (cleaned, minutes_per_casting, setup_minutes, existing["id"]),
            )
        else:
            store.insert_audited_row(
                entry,
                "part_routings",
                {
                    "code": cleaned,
                    "part_number": part,
                    "resource_kind": kind,
                    "minutes_per_casting": minutes_per_casting,
                    "setup_minutes": setup_minutes,
                },
                "part routing",
                cleaned,
            )
    return get_routing(store, part)


def get_routing(store: Store, part_number: str) -> dict[str, Any]:
    part = clean_text(part_number, "part number")
    lines = store.rows(
        "SELECT * FROM part_routings WHERE part_number = ? ORDER BY resource_kind", (part,)
    )
    if not lines:
        raise ConflictError(f"no routing for part {part}")
    return {
        "part_number": part,
        "lines": lines,
        "total_minutes_per_casting": sum(int(line["minutes_per_casting"]) for line in lines),
    }


def create_scenario(
    store: Store, actor: str | None, code: str, name: str, horizon_days: int
) -> dict[str, Any]:
    require_positive(horizon_days, "scenario horizon")
    cleaned = clean_code(code, "scenario code")
    store.insert_audited(
        actor,
        "capacity_scenario",
        cleaned,
        f"horizon_days={horizon_days}",
        "capacity_scenarios",
        {"code": cleaned, "name": clean_text(name, "scenario name"), "horizon_days": horizon_days},
        "capacity scenario",
    )
    return get_scenario(store, cleaned)


def get_scenario(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM capacity_scenarios WHERE code = ?", code, "capacity scenario",
        "scenario code",
    )  # fmt: skip
    row["demands"] = store.rows(
        "SELECT * FROM capacity_demands WHERE scenario_id = ? ORDER BY due_on, code",
        (row["id"],),
    )
    row["evaluations"] = store.rows(
        "SELECT * FROM capacity_evaluations WHERE scenario_id = ? "
        "ORDER BY utilisation_bp DESC, resource_kind",
        (row["id"],),
    )
    return row


def add_demand(
    store: Store,
    actor: str | None,
    code: str,
    scenario_code: str,
    part_number: str,
    quantity: int,
    due_on: str | None = None,
) -> dict[str, Any]:
    require_positive(quantity, "demand quantity")
    due = parse_date(due_on, "due date").isoformat() if due_on else None
    with store.audited(actor, "create", "capacity_demand", code) as entry:
        scenario = get_scenario(store, scenario_code)
        if scenario["status"] == "archived":
            raise ConflictError(f"scenario {scenario['code']} is archived")
        entry.detail = f"scenario={scenario['code']} part={part_number} qty={quantity}"
        store.insert_audited_row(
            entry,
            "capacity_demands",
            {
                "code": clean_code(code, "demand code"),
                "scenario_id": scenario["id"],
                "part_number": clean_text(part_number, "part number"),
                "quantity": quantity,
                "due_on": due,
            },
            "capacity demand",
            code,
        )
    return get_scenario(store, scenario_code)
