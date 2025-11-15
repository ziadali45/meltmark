"""Bulk gas tanks: oxygen, nitrogen, argon, carbon dioxide and
propane delivered by tanker into yard tanks.

Level is arithmetic, not a gauge reading: deliveries add,
metered consumption subtracts, and a stocktake adjustment is
recorded signed with its reason in notes. Consumption beyond
the recorded level is refused, because either the meter or
the delivery paperwork is wrong and both matter."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def create_tank(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    gas: str,
    capacity_litres: int,
    reorder_litres: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one bulk gas tank with capacity and reorder point."""
    cleaned = clean_code(code, "tank code")
    chosen = specs.check_member(gas, specs.BULK_GASES, "gas")
    require_positive(capacity_litres, "capacity litres")
    if reorder_litres < 0 or reorder_litres > capacity_litres:
        raise ValidationError("reorder litres must be between zero and capacity")
    store.insert_audited(
        actor,
        "gas_tank",
        cleaned,
        f"gas={chosen} capacity_litres={capacity_litres}",
        "gas_tanks",
        {
            "code": cleaned,
            "name": clean_text(name, "tank name"),
            "gas": chosen,
            "capacity_litres": capacity_litres,
            "reorder_litres": reorder_litres,
            "status": "in_service",
            "notes": notes.strip(),
        },
        "gas tank",
    )
    return get_tank(store, cleaned)


def _level(events: Rows) -> int:
    total = 0
    for event in events:
        litres = int(event["litres"])
        if event["kind"] == "delivery":
            total += litres
        elif event["kind"] == "consumption":
            total -= litres
        else:
            total += litres
    return total


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "gas_events", "tank_id", "events", "event_on, code")
    for row in rows:
        events = row["events"]
        level = _level(events)
        row["level_litres"] = level
        row["level_bp"] = level * 10000 // int(row["capacity_litres"])
        row["below_reorder"] = level <= int(row["reorder_litres"])
        row["delivered_litres"] = sum(int(e["litres"]) for e in events if e["kind"] == "delivery")
        row["consumed_litres"] = sum(int(e["litres"]) for e in events if e["kind"] == "consumption")
        row["delivery_cost_cents"] = sum(int(e["cost_cents"]) for e in events)
    return rows


def get_tank(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM gas_tanks WHERE code = ?", code, "gas tank", "tank code")
    return _decorate(store, [row])[0]


def list_tanks(
    store: Store,
    gas: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM gas_tanks",
        [
            specs.member_filter("gas = ?", gas, specs.BULK_GASES, "gas"),
            specs.member_filter("status = ?", status, specs.GAS_TANK_STATUSES, "status"),
        ],
        "gas, code",
    )
    return _decorate(store, rows)


# In service, isolated, retired; retired is terminal.
set_tank_status = transitions.status_setter(
    "gas_tank", "gas_tanks", "gas tank", get_tank,
    specs.GAS_TANK_STATUSES, final=("retired",),
    final_suffix="; status is final", action="gas_tank_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def record_event(
    store: Store,
    actor: str | None,
    code: str,
    tank_code: str,
    kind: str,
    litres: int,
    cost_cents: int = 0,
    event_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record a delivery, metered consumption or signed adjustment.

    Deliveries may not overfill the tank and consumption may not
    exceed the recorded level; adjustments are signed and must
    keep the level inside the tank."""
    cleaned = clean_code(code, "event code")
    tank = get_tank(store, tank_code)
    if tank["status"] == "retired":
        raise ConflictError(f"gas tank {tank['code']} is retired; events closed")
    chosen = specs.check_member(kind, specs.GAS_EVENT_KINDS, "event kind")
    if cost_cents < 0:
        raise ValidationError("cost must not be negative")
    level = int(tank["level_litres"])
    capacity = int(tank["capacity_litres"])
    if chosen == "delivery":
        require_positive(litres, "delivery litres")
        if level + litres > capacity:
            raise ConflictError(
                f"delivery of {litres} litres overfills tank {tank['code']} "
                f"at {level} of {capacity} litres"
            )
    elif chosen == "consumption":
        require_positive(litres, "consumption litres")
        if litres > level:
            raise ConflictError(
                f"consumption of {litres} litres exceeds level {level} in tank {tank['code']}"
            )
    else:
        if litres == 0:
            raise ValidationError("adjustment litres must not be zero")
        if not 0 <= level + litres <= capacity:
            raise ConflictError(
                f"adjustment of {litres} litres takes tank {tank['code']} "
                f"outside 0..{capacity} litres"
            )
    store.insert_audited(
        actor,
        "gas_event",
        cleaned,
        f"tank={tank['code']} kind={chosen} litres={litres}",
        "gas_events",
        {
            "code": cleaned,
            "tank_id": tank["id"],
            "kind": chosen,
            "litres": litres,
            "event_on": date_or_today(event_on, "event on"),
            "cost_cents": cost_cents,
            "notes": notes.strip(),
        },
        "gas event",
    )
    return get_tank(store, str(tank["code"]))


def gas_report(store: Store) -> dict[str, Any]:
    """Levels by gas, tanks at or below reorder point, spend."""
    tanks = [t for t in list_tanks(store) if t["status"] != "retired"]
    by_gas: dict[str, dict[str, int]] = {}
    for tank in tanks:
        entry = by_gas.setdefault(
            str(tank["gas"]), {"level_litres": 0, "consumed_litres": 0, "cost_cents": 0}
        )
        entry["level_litres"] += int(tank["level_litres"])
        entry["consumed_litres"] += int(tank["consumed_litres"])
        entry["cost_cents"] += int(tank["delivery_cost_cents"])
    return {
        "tanks": len(tanks),
        "below_reorder": [
            {
                "code": t["code"],
                "gas": t["gas"],
                "level_litres": t["level_litres"],
                "reorder_litres": t["reorder_litres"],
            }
            for t in tanks
            if t["below_reorder"] and t["status"] == "in_service"
        ],
        "by_gas": [{"gas": gas, **totals} for gas, totals in sorted(by_gas.items())],
    }
