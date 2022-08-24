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


MATERIAL_LOT_SECTIONS: tuple[tuple[str, Handler], ...] = (("material_lots", _material_lot),)
OPERATION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    ("material_consumptions", _consumption),
    ("material_adjustments", _adjustment),
)
