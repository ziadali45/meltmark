"""Local exhaust ventilation: hoods that capture fume and dust
at source over shakeout, fettling and pouring.

Capture is a measured velocity, not a running fan: each hood
records the face velocity it was designed for, readings judge
the measured velocity against that design, and a hood under
three quarters of design is failing to capture whatever its
status says. Filter changes are priced so extraction upkeep is
visible per hood."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, due_after, require_positive

# A reading is due at least every 90 days per hood; older than
# that the capture claim is stale.
_READING_INTERVAL_DAYS = 90


def capture_verdict(design_milli_ms: int, measured_milli_ms: int) -> str:
    """Pass at 90% of design velocity or better, watch from 75%,
    fail below that: the hood is not capturing at source."""
    if measured_milli_ms * 100 >= design_milli_ms * 90:
        return "pass"
    if measured_milli_ms * 100 >= design_milli_ms * 75:
        return "watch"
    return "fail"


def create_hood(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    design_velocity_milli_ms: int,
    area: str = "",
    duct_diameter_mm: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one extraction hood with its design face velocity."""
    cleaned = clean_code(code, "hood code")
    chosen = specs.check_member(kind, specs.LEV_HOOD_KINDS, "hood kind")
    require_positive(design_velocity_milli_ms, "design velocity")
    if duct_diameter_mm < 0:
        raise ValidationError("duct diameter must not be negative")
    store.insert_audited(
        actor,
        "lev_hood",
        cleaned,
        f"kind={chosen} design_milli_ms={design_velocity_milli_ms}",
        "lev_hoods",
        {
            "code": cleaned,
            "name": clean_text(name, "hood name"),
            "area": area.strip(),
            "kind": chosen,
            "design_velocity_milli_ms": design_velocity_milli_ms,
            "duct_diameter_mm": duct_diameter_mm,
            "status": "standby",
            "notes": notes.strip(),
        },
        "lev hood",
    )
    return get_hood(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "lev_readings", "hood_id", "readings", "read_on, code")
    store.attach_children(
        rows, "lev_filter_changes", "hood_id", "filter_changes", "changed_on, code"
    )
    for row in rows:
        readings = row["readings"]
        latest = readings[-1] if readings else None
        row["reading_count"] = len(readings)
        row["latest_verdict"] = latest["verdict"] if latest else None
        row["latest_read_on"] = latest["read_on"] if latest else None
        row["next_reading_due_on"] = (
            due_after(str(latest["read_on"]), _READING_INTERVAL_DAYS) if latest else None
        )
        row["filter_change_count"] = len(row["filter_changes"])
        row["filter_cost_cents"] = sum(
            int(change["cost_cents"]) for change in row["filter_changes"]
        )
    return rows


def get_hood(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM lev_hoods WHERE code = ?", code, "lev hood", "hood code")
    return _decorate(store, [row])[0]


def list_hoods(
    store: Store,
    area: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM lev_hoods",
        [
            ("area = ?", area.strip() if area else None),
            specs.member_filter("status = ?", status, specs.LEV_HOOD_STATUSES, "status"),
        ],
        "area, code",
    )
    return _decorate(store, rows)


# Running, standby, maintenance, retired; retired is terminal.
set_hood_status = transitions.status_setter(
    "lev_hood", "lev_hoods", "lev hood", get_hood,
    specs.LEV_HOOD_STATUSES, final=("retired",),
    final_suffix="; status is final", action="lev_hood_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip
