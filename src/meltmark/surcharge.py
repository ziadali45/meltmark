"""Metal surcharge: index series against an agreed base price.

Each index names a metal and the base cents per kilogram the
casting price was struck at. Period points record the published
index value; the surcharge for a weight is the movement from
base times the weight, floored at zero unless the agreement
passes falls through, which is stated per quote, never assumed.
A period recorded twice is refused: corrections are new points
in a later period, so history stays auditable."""

import re
from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive

_PERIOD = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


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


def record_point(
    store: Store,
    actor: str | None,
    code: str,
    index_code: str,
    period: str,
    value_cents_per_kg: int,
    notes: str = "",
) -> dict[str, Any]:
    """Record one period value; a period is recorded once only."""
    cleaned = clean_code(code, "point code")
    index = get_index(store, index_code)
    if index["status"] == "retired":
        raise ConflictError(f"surcharge index {index['code']} is retired; points closed")
    if not _PERIOD.match(period.strip()):
        raise ValidationError(f"period must be YYYY-MM, got {period!r}")
    require_positive(value_cents_per_kg, "value cents per kg")
    if any(point["period"] == period.strip() for point in index["points"]):
        raise ConflictError(f"index {index['code']} already has a point for {period.strip()}")
    store.insert_audited(
        actor,
        "surcharge_point",
        cleaned,
        f"index={index['code']} period={period.strip()} value={value_cents_per_kg}",
        "surcharge_points",
        {
            "code": cleaned,
            "index_id": index["id"],
            "period": period.strip(),
            "value_cents_per_kg": value_cents_per_kg,
            "notes": notes.strip(),
        },
        "surcharge point",
    )
    return get_index(store, str(index["code"]))


def quote_surcharge(
    store: Store,
    index_code: str,
    weight_kg: int,
    pass_through_falls: bool = False,
) -> dict[str, Any]:
    """Surcharge for one weight at the latest recorded period.

    Falls below base floor at zero unless the agreement passes
    them through, which the caller states explicitly."""
    index = get_index(store, index_code)
    require_positive(weight_kg, "weight kg")
    if index["latest_cents_per_kg"] is None:
        raise ConflictError(f"index {index['code']} has no recorded points to quote from")
    movement = int(index["movement_cents_per_kg"])
    applied = movement if pass_through_falls else max(0, movement)
    return {
        "index": index["code"],
        "metal": index["metal"],
        "period": index["latest_period"],
        "base_cents_per_kg": index["base_cents_per_kg"],
        "latest_cents_per_kg": index["latest_cents_per_kg"],
        "movement_cents_per_kg": movement,
        "applied_cents_per_kg": applied,
        "weight_kg": weight_kg,
        "surcharge_cents": applied * weight_kg,
    }


def surcharge_report(store: Store) -> dict[str, Any]:
    """Movement by index; indexes with no points cannot quote and
    are named rather than silently skipped."""
    indexes = [i for i in list_indexes(store) if i["status"] != "retired"]
    return {
        "indexes": len(indexes),
        "movements": [
            {
                "code": i["code"],
                "metal": i["metal"],
                "latest_period": i["latest_period"],
                "movement_cents_per_kg": i["movement_cents_per_kg"],
                "movement_bp": i["movement_bp"],
            }
            for i in indexes
            if i["point_count"]
        ],
        "without_points": [i["code"] for i in indexes if not i["point_count"]],
    }
