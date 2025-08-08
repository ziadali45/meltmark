"""Metal surcharge: index series against an agreed base price.

Each index names a metal and the base cents per kilogram the
casting price was struck at. Period points record the published
index value; the surcharge for a weight is the movement from
base times the weight, floored at zero unless the agreement
passes falls through, which is stated per quote, never assumed.
A period recorded twice is refused: corrections are new points
in a later period, so history stays auditable."""

from typing import Any

from meltmark import specs, transitions
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive


def create_index(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    metal: str,
    base_cents_per_kg: int,
    notes: str = "",
) -> dict[str, Any]:
    """Register one surcharge index with its base price."""
    cleaned = clean_code(code, "index code")
    chosen = specs.check_member(metal, specs.SURCHARGE_METALS, "metal")
    require_positive(base_cents_per_kg, "base cents per kg")
    store.insert_audited(
        actor,
        "surcharge_index",
        cleaned,
        f"metal={chosen} base_cents_per_kg={base_cents_per_kg}",
        "surcharge_indexes",
        {
            "code": cleaned,
            "name": clean_text(name, "index name"),
            "metal": chosen,
            "base_cents_per_kg": base_cents_per_kg,
            "status": "active",
            "notes": notes.strip(),
        },
        "surcharge index",
    )
    return get_index(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "surcharge_points", "index_id", "points", "period, code")
    for row in rows:
        points = row["points"]
        latest = points[-1] if points else None
        row["point_count"] = len(points)
        row["latest_period"] = latest["period"] if latest else None
        row["latest_cents_per_kg"] = latest["value_cents_per_kg"] if latest else None
        row["movement_cents_per_kg"] = (
            int(latest["value_cents_per_kg"]) - int(row["base_cents_per_kg"]) if latest else None
        )
        row["movement_bp"] = (
            int(row["movement_cents_per_kg"]) * 10000 // int(row["base_cents_per_kg"])
            if latest
            else None
        )
    return rows


def get_index(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM surcharge_indexes WHERE code = ?", code, "surcharge index", "index code"
    )
    return _decorate(store, [row])[0]


def list_indexes(
    store: Store,
    metal: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM surcharge_indexes",
        [
            specs.member_filter("metal = ?", metal, specs.SURCHARGE_METALS, "metal"),
            specs.member_filter("status = ?", status, specs.SURCHARGE_INDEX_STATUSES, "status"),
        ],
        "metal, code",
    )
    return _decorate(store, rows)


# Active, suspended, retired; retired is terminal.
set_index_status = transitions.status_setter(
    "surcharge_index", "surcharge_indexes", "surcharge index", get_index,
    specs.SURCHARGE_INDEX_STATUSES, final=("retired",),
    final_suffix="; status is final", action="surcharge_index_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip
