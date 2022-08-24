"""Bundle import for inventory, energy, maintenance and audit sections.

Recorded rows are restored without re-applying their effects: a lot's
remaining mass already reflects its consumptions, an asset's status already
reflects its work orders, and imported audit rows are appended — the
existing audit trail is never wiped or rewritten."""

from collections.abc import Callable
from typing import Any

from meltmark import specs
from meltmark.bundle_rows import (
    insert_recorded,
    integer,
    nested,
    opt_int,
    opt_text,
    resolve,
    row,
    text,
)
from meltmark.store import Store, utc_now

Handler = Callable[[Store, str, Any, int], None]


def _material_lot(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "material_lots",
        index,
        {
            "code",
            "kind",
            "supplier",
            "grade",
            "alloy_code",
            "received_g",
            "remaining_g",
            "cost_cents_per_kg",
            "reorder_g",
            "received_at",
            "created_at",
            "chemistry",
        },
    )
    code = text(data, "code")
    lot_id = insert_recorded(
        store,
        "material_lot",
        {
            "code": code,
            "kind": specs.check_member(text(data, "kind"), specs.MATERIAL_KINDS, "material kind"),
            "supplier": text(data, "supplier"),
            "grade": opt_text(data, "grade") or "",
            "alloy_id": resolve(store, "alloy", opt_text(data, "alloy_code")),
            "received_g": integer(data, "received_g"),
            "remaining_g": integer(data, "remaining_g"),
            "cost_cents_per_kg": integer(data, "cost_cents_per_kg")
            if "cost_cents_per_kg" in data
            else 0,
            "reorder_g": integer(data, "reorder_g") if "reorder_g" in data else 0,
            "received_at": text(data, "received_at"),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    for j, item in enumerate(nested(data, "chemistry", "material_lots", index)):
        entry = row(item, f"material_lots[{index}].chemistry", j, {"element", "bp"})
        store.conn.execute(
            "INSERT INTO material_chemistry (lot_id, element, bp) VALUES (?, ?, ?)",
            (lot_id, specs.check_element(text(entry, "element")), integer(entry, "bp")),
        )
    store.audit(actor, "import", "material_lot", code)


def _consumption(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "material_consumptions",
        index,
        {"lot_code", "heat_code", "mass_g", "mode", "created_at"},
    )
    store.conn.execute(
        "INSERT INTO material_consumptions (lot_id, heat_id, mass_g, mode, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            resolve(store, "material_lot", text(data, "lot_code")),
            resolve(store, "heat", text(data, "heat_code")),
            integer(data, "mass_g"),
            specs.check_member(opt_text(data, "mode") or "fifo", specs.CONSUMPTION_MODES, "mode"),
            opt_text(data, "created_at") or utc_now(),
        ),
    )
    store.audit(actor, "import", "material_consumption", text(data, "lot_code"))


def _adjustment(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw, "material_adjustments", index, {"lot_code", "delta_g", "reason", "actor", "created_at"}
    )
    store.conn.execute(
        "INSERT INTO material_adjustments (lot_id, delta_g, reason, actor, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            resolve(store, "material_lot", text(data, "lot_code")),
            integer(data, "delta_g"),
            text(data, "reason"),
            text(data, "actor"),
            opt_text(data, "created_at") or utc_now(),
        ),
    )
    store.audit(actor, "import", "material_adjustment", text(data, "lot_code"))


def _meter(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "meter_readings",
        index,
        {"asset_kind", "asset_code", "reading_milli_kwh", "recorded_at", "actor", "created_at"},
    )
    insert_recorded(
        store,
        "meter_reading",
        {
            "asset_kind": specs.check_member(
                text(data, "asset_kind"), specs.ASSET_KINDS, "asset kind"
            ),
            "asset_code": text(data, "asset_code"),
            "reading_milli_kwh": integer(data, "reading_milli_kwh"),
            "recorded_at": text(data, "recorded_at"),
            "actor": text(data, "actor"),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
    )
    store.audit(actor, "import", "meter_reading", text(data, "asset_code"))


def _energy_entry(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "energy_entries",
        index,
        {
            "source_kind",
            "heat_code",
            "cycle_code",
            "asset_kind",
            "asset_code",
            "milli_kwh",
            "price_cents_per_kwh",
            "recorded_at",
            "created_at",
        },
    )
    source = specs.check_member(text(data, "source_kind"), specs.ENERGY_SOURCES, "source")
    insert_recorded(
        store,
        "energy_entry",
        {
            "source_kind": source,
            "heat_id": resolve(store, "heat", opt_text(data, "heat_code")),
            "cycle_id": resolve(store, "treatment_cycle", opt_text(data, "cycle_code")),
            "asset_kind": specs.check_member(
                text(data, "asset_kind"), specs.ASSET_KINDS, "asset kind"
            ),
            "asset_code": text(data, "asset_code"),
            "milli_kwh": integer(data, "milli_kwh"),
            "price_cents_per_kwh": integer(data, "price_cents_per_kwh")
            if "price_cents_per_kwh" in data
            else 0,
            "recorded_at": text(data, "recorded_at"),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
    )
    store.audit(actor, "import", "energy_entry", text(data, "asset_code"))


def _plan(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "maintenance_plans",
        index,
        {
            "code",
            "asset_kind",
            "asset_code",
            "title",
            "interval_days",
            "interval_heats",
            "lining_threshold",
            "baseline_heats",
            "last_done_at",
            "next_due_at",
            "status",
            "created_at",
        },
    )
    code = text(data, "code")
    insert_recorded(
        store,
        "maintenance_plan",
        {
            "code": code,
            "asset_kind": specs.check_member(
                text(data, "asset_kind"), specs.ASSET_KINDS, "asset kind"
            ),
            "asset_code": text(data, "asset_code"),
            "title": text(data, "title"),
            "interval_days": opt_int(data, "interval_days"),
            "interval_heats": opt_int(data, "interval_heats"),
            "lining_threshold": opt_int(data, "lining_threshold"),
            "baseline_heats": integer(data, "baseline_heats") if "baseline_heats" in data else 0,
            "last_done_at": opt_text(data, "last_done_at"),
            "next_due_at": opt_text(data, "next_due_at"),
            "status": specs.check_member(
                opt_text(data, "status") or "active", specs.PLAN_STATUSES, "status"
            ),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    store.audit(actor, "import", "maintenance_plan", code)


def _work_order(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "work_orders",
        index,
        {
            "code",
            "plan_code",
            "asset_kind",
            "asset_code",
            "kind",
            "title",
            "status",
            "due_at",
            "started_at",
            "completed_at",
            "downtime_minutes",
            "notes",
            "created_at",
        },
    )
    code = text(data, "code")
    insert_recorded(
        store,
        "work_order",
        {
            "code": code,
            "plan_id": resolve(store, "maintenance_plan", opt_text(data, "plan_code")),
            "asset_kind": specs.check_member(
                text(data, "asset_kind"), specs.ASSET_KINDS, "asset kind"
            ),
            "asset_code": text(data, "asset_code"),
            "kind": specs.check_member(
                text(data, "kind"), specs.WORK_ORDER_KINDS, "work order kind"
            ),
            "title": text(data, "title"),
            "status": specs.check_member(
                opt_text(data, "status") or "open", specs.WORK_ORDER_STATUSES, "status"
            ),
            "due_at": opt_text(data, "due_at"),
            "started_at": opt_text(data, "started_at"),
            "completed_at": opt_text(data, "completed_at"),
            "downtime_minutes": opt_int(data, "downtime_minutes"),
            "notes": opt_text(data, "notes") or "",
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    store.audit(actor, "import", "work_order", code)


def _relining(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "relining_records",
        index,
        {
            "work_order_code",
            "asset_kind",
            "asset_code",
            "previous_heats",
            "lining_limit",
            "completed_at",
            "actor",
        },
    )
    insert_recorded(
        store,
        "relining_record",
        {
            "work_order_id": resolve(store, "work_order", text(data, "work_order_code")),
            "asset_kind": specs.check_member(
                text(data, "asset_kind"), specs.ASSET_KINDS, "asset kind"
            ),
            "asset_code": text(data, "asset_code"),
            "previous_heats": integer(data, "previous_heats"),
            "lining_limit": opt_int(data, "lining_limit"),
            "completed_at": text(data, "completed_at"),
            "actor": text(data, "actor"),
        },
    )
    store.audit(actor, "import", "relining_record", text(data, "asset_code"))


def _audit_entry(store: Store, actor: str, raw: Any, index: int) -> None:
    # Append-only: imported history joins the trail; nothing is deleted,
    # and the import itself remains audited by the other sections.
    data = row(
        raw, "audit", index, {"actor", "action", "entity", "entity_code", "detail", "created_at"}
    )
    insert_recorded(
        store,
        "audit_entry",
        {
            "actor": text(data, "actor"),
            "action": text(data, "action"),
            "entity": text(data, "entity"),
            "entity_code": text(data, "entity_code"),
            "detail": opt_text(data, "detail") or "",
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
    )


MATERIAL_LOT_SECTIONS: tuple[tuple[str, Handler], ...] = (("material_lots", _material_lot),)
OPERATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    ("material_consumptions", _consumption),
    ("material_adjustments", _adjustment),
    ("meter_readings", _meter),
    ("energy_entries", _energy_entry),
    ("maintenance_plans", _plan),
    ("work_orders", _work_order),
    ("relining_records", _relining),
    ("audit", _audit_entry),
)
