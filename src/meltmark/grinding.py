"""Grinding wheels: ring tests gate mounting, dressing and
wear move the diameter toward the discard limit.

A wheel with no passing ring test, a quarantined wheel, or a
wheel at its discard diameter cannot be mounted; a failed
ring test quarantines the wheel at once."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code


def create_wheel(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    diameter_mm: int,
    discard_mm: int = 0,
    max_rpm: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one grinding wheel at its new diameter."""
    cleaned = clean_code(code, "wheel code")
    if kind not in specs.GRIND_WHEEL_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.GRIND_WHEEL_KINDS)}")
    if diameter_mm <= 0 or discard_mm < 0 or discard_mm >= diameter_mm:
        raise ValidationError("diameter must exceed the discard diameter")
    store.insert_audited(
        actor,
        "grind_wheel",
        cleaned,
        f"kind={kind} diameter_mm={diameter_mm}",
        "grind_wheels",
        {
            "code": cleaned,
            "kind": kind,
            "diameter_mm": diameter_mm,
            "discard_mm": discard_mm,
            "max_rpm": max_rpm,
            "status": "in_stock",
            "notes": notes.strip(),
        },
        "grinding wheel",
    )
    return get_wheel(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "grind_events", "wheel_id", "events", "event_on, code")
    for row in rows:
        events = row["events"]
        ring = [e for e in events if e["event_kind"] == "ring_test"]
        row["events_count"] = len(events)
        row["dressings"] = sum(1 for e in events if e["event_kind"] == "dress")
        row["ring_verdict"] = ring[-1]["verdict"] if ring else None
        row["wear_left_mm"] = int(row["diameter_mm"]) - int(row["discard_mm"])
        row["at_discard"] = int(row["diameter_mm"]) <= int(row["discard_mm"])
    return rows


def get_wheel(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM grind_wheels WHERE code = ?", code, "wheel", "wheel code")
    return _decorate(store, [row])[0]


def list_wheels(store: Store, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM grind_wheels",
        [specs.member_filter("status = ?", status, specs.GRIND_WHEEL_STATUSES, "status")],
        "kind, code",
    )
    return _decorate(store, rows)


# In stock, mounted, quarantined, discarded; discarded is final.
set_wheel_status = transitions.status_setter(
    "grind_wheel", "grind_wheels", "wheel", get_wheel,
    specs.GRIND_WHEEL_STATUSES, final=("discarded",),
    final_suffix="; status is final", action="grind_wheel_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip
