"""Grinding wheels: ring tests gate mounting, dressing and
wear move the diameter toward the discard limit.

A wheel with no passing ring test, a quarantined wheel, or a
wheel at its discard diameter cannot be mounted; a failed
ring test quarantines the wheel at once."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, date_or_today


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


def _event(
    store: Store,
    actor: str | None,
    code: str,
    wheel: dict[str, Any],
    event_kind: str,
    diameter_mm: int = 0,
    verdict: str = "",
    machine_code: str = "",
    event_on: str | None = None,
    notes: str = "",
) -> None:
    store.insert_audited(
        actor,
        "grind_event",
        clean_code(code, "event code"),
        f"wheel={wheel['code']} kind={event_kind}",
        "grind_events",
        {
            "code": clean_code(code, "event code"),
            "wheel_id": wheel["id"],
            "event_kind": event_kind,
            "diameter_mm": diameter_mm,
            "verdict": verdict,
            "machine_code": machine_code.strip(),
            "event_on": date_or_today(event_on, "event date"),
            "notes": notes.strip(),
        },
        "grinding event",
    )


def ring_test(
    store: Store,
    actor: str | None,
    code: str,
    wheel_code: str,
    verdict: str,
    event_on: str | None = None,
) -> dict[str, Any]:
    """Record a ring test; failure quarantines the wheel."""
    if verdict not in specs.RING_TEST_VERDICTS:
        raise ValidationError(f"verdict must be one of {', '.join(specs.RING_TEST_VERDICTS)}")
    wheel = get_wheel(store, wheel_code)
    _event(store, actor, code, wheel, "ring_test", verdict=verdict, event_on=event_on)
    if verdict == "fail":
        set_wheel_status(store, actor, str(wheel["code"]), "quarantined")
    return get_wheel(store, str(wheel["code"]))


def mount(
    store: Store,
    actor: str | None,
    code: str,
    wheel_code: str,
    machine_code: str,
    event_on: str | None = None,
) -> dict[str, Any]:
    """Mount a ring-tested wheel above its discard diameter."""
    wheel = get_wheel(store, wheel_code)
    if wheel["status"] != "in_stock":
        raise ConflictError(f"wheel {wheel['code']} is {wheel['status']}; cannot mount")
    if wheel["ring_verdict"] != "pass":
        raise ConflictError(f"wheel {wheel['code']} has no passing ring test")
    if wheel["at_discard"]:
        raise ConflictError(f"wheel {wheel['code']} is at its discard diameter")
    _event(store, actor, code, wheel, "mount", machine_code=machine_code, event_on=event_on)
    set_wheel_status(store, actor, str(wheel["code"]), "mounted")
    return get_wheel(store, str(wheel["code"]))


def dress(
    store: Store,
    actor: str | None,
    code: str,
    wheel_code: str,
    diameter_mm: int,
    event_on: str | None = None,
) -> dict[str, Any]:
    """Dress or measure the wheel down to a new diameter."""
    wheel = get_wheel(store, wheel_code)
    if diameter_mm <= 0 or diameter_mm > int(wheel["diameter_mm"]):
        raise ValidationError("new diameter must not exceed the current diameter")
    _event(store, actor, code, wheel, "dress", diameter_mm=diameter_mm, event_on=event_on)
    with store.audited(actor, "grind_wheel_diameter", "grind_wheel", str(wheel["code"])) as e:
        e.detail = f"diameter_mm={wheel['diameter_mm']}->{diameter_mm}"
        store.conn.execute(
            "UPDATE grind_wheels SET diameter_mm = ? WHERE id = ?", (diameter_mm, wheel["id"])
        )
    return get_wheel(store, str(wheel["code"]))


def report(store: Store) -> dict[str, Any]:
    """Wheels needing attention: untested, quarantined, worn."""
    wheels = list_wheels(store)
    return {
        "wheels": len(wheels),
        "mounted": sum(1 for w in wheels if w["status"] == "mounted"),
        "untested": [w["code"] for w in wheels if w["ring_verdict"] is None],
        "quarantined": [w["code"] for w in wheels if w["status"] == "quarantined"],
        "near_discard": [
            {"code": w["code"], "wear_left_mm": w["wear_left_mm"]}
            for w in wheels
            if w["status"] != "discarded" and int(w["wear_left_mm"]) <= 10
        ],
        "by_kind": {
            kind: sum(1 for w in wheels if w["kind"] == kind) for kind in specs.GRIND_WHEEL_KINDS
        },
    }
