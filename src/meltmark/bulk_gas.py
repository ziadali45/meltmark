"""Bulk gas tanks: oxygen, nitrogen, argon, carbon dioxide and
propane delivered by tanker into yard tanks.

Level is arithmetic, not a gauge reading: deliveries add,
metered consumption subtracts, and a stocktake adjustment is
recorded signed with its reason in notes. Consumption beyond
the recorded level is refused, because either the meter or
the delivery paperwork is wrong and both matter."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive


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
