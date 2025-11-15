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
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    date_or_today,
    due_after,
    overdue_entry,
    require_positive,
)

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


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    hood_code: str,
    face_velocity_milli_ms: int,
    duct_pressure_pa: int = 0,
    read_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Measure one hood; the verdict is judged against design."""
    cleaned = clean_code(code, "reading code")
    hood = get_hood(store, hood_code)
    if hood["status"] == "retired":
        raise ConflictError(f"lev hood {hood['code']} is retired; readings closed")
    require_positive(face_velocity_milli_ms, "face velocity")
    if duct_pressure_pa < 0:
        raise ValidationError("duct pressure must not be negative")
    verdict = capture_verdict(int(hood["design_velocity_milli_ms"]), face_velocity_milli_ms)
    store.insert_audited(
        actor,
        "lev_reading",
        cleaned,
        f"hood={hood['code']} verdict={verdict}",
        "lev_readings",
        {
            "code": cleaned,
            "hood_id": hood["id"],
            "read_on": date_or_today(read_on, "read on"),
            "face_velocity_milli_ms": face_velocity_milli_ms,
            "duct_pressure_pa": duct_pressure_pa,
            "verdict": verdict,
            "notes": notes.strip(),
        },
        "lev reading",
    )
    return get_hood(store, str(hood["code"]))


def record_filter_change(
    store: Store,
    actor: str | None,
    code: str,
    hood_code: str,
    kind: str,
    pressure_drop_pa: int = 0,
    cost_cents: int = 0,
    changed_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one filter change with its cost and pressure drop."""
    cleaned = clean_code(code, "filter change code")
    hood = get_hood(store, hood_code)
    chosen = specs.check_member(kind, specs.LEV_FILTER_KINDS, "filter kind")
    if pressure_drop_pa < 0 or cost_cents < 0:
        raise ValidationError("pressure drop and cost must not be negative")
    store.insert_audited(
        actor,
        "lev_filter_change",
        cleaned,
        f"hood={hood['code']} kind={chosen} cost_cents={cost_cents}",
        "lev_filter_changes",
        {
            "code": cleaned,
            "hood_id": hood["id"],
            "kind": chosen,
            "changed_on": date_or_today(changed_on, "changed on"),
            "pressure_drop_pa": pressure_drop_pa,
            "cost_cents": cost_cents,
            "notes": notes.strip(),
        },
        "lev filter change",
    )
    return get_hood(store, str(hood["code"]))


def lev_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Capture health: failing and watch hoods, stale readings,
    filter spend. Exit-1 facts are the fail and overdue lists."""
    day = as_of_date(as_of)
    hoods = [hood for hood in list_hoods(store) if hood["status"] != "retired"]
    failing = [
        {"code": h["code"], "area": h["area"], "latest_read_on": h["latest_read_on"]}
        for h in hoods
        if h["latest_verdict"] == "fail"
    ]
    watching = [h["code"] for h in hoods if h["latest_verdict"] == "watch"]
    overdue = [
        overdue_entry(str(h["code"]), str(h["next_reading_due_on"]), day)
        for h in hoods
        if h["next_reading_due_on"] is not None and str(h["next_reading_due_on"]) < day.isoformat()
    ]
    unmeasured = [h["code"] for h in hoods if h["reading_count"] == 0]
    return {
        "as_of": day.isoformat(),
        "hoods": len(hoods),
        "running": sum(1 for h in hoods if h["status"] == "running"),
        "failing_capture": failing,
        "watch_capture": watching,
        "overdue_readings": overdue,
        "never_measured": unmeasured,
        "filter_cost_cents": sum(int(h["filter_cost_cents"]) for h in hoods),
    }
