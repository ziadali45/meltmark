"""Shift handover: what one shift leaves for the next. Items carry an
area and severity; the incoming lead acknowledges the handover, each
item is resolved with a note or carried into the next handover by
name, and closing refuses while anything is still open."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, parse_date


def _handover_row(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM shift_handovers WHERE code = ?",
        clean_code(code, "handover code"),
        "shift handover",
        "handover code",
    )


def _items(store: Store, handover_id: int) -> Rows:
    return store.rows(
        "SELECT code, area, severity, title, detail, status, "
        "carried_to_code, resolution FROM handover_items "
        "WHERE handover_id = ? ORDER BY severity DESC, id",
        (handover_id,),
    )


def create_handover(
    store: Store,
    actor: str | None,
    code: str,
    shift_on: str,
    outgoing_shift: str,
    incoming_shift: str,
    *,
    outgoing_lead: str = "",
) -> dict[str, Any]:
    """Open a handover between two named shifts on a date. The same
    pair on the same date is one handover, not two."""
    day = parse_date(shift_on, "shift on")
    outgoing = clean_text(outgoing_shift, "outgoing shift")
    incoming = clean_text(incoming_shift, "incoming shift")
    if outgoing == incoming:
        raise ValidationError("outgoing and incoming shifts must differ")
    store.insert_audited(
        actor,
        "shift_handover",
        clean_code(code, "handover code"),
        f"{day.isoformat()} {outgoing} -> {incoming}",
        "shift_handovers",
        {
            "code": clean_code(code, "handover code"),
            "shift_on": day.isoformat(),
            "outgoing_shift": outgoing,
            "incoming_shift": incoming,
            "outgoing_lead": outgoing_lead.strip(),
        },
        "shift handover",
    )
    return get_handover(store, code)


def add_item(
    store: Store,
    actor: str | None,
    code: str,
    handover_code: str,
    area: str,
    title: str,
    *,
    severity: str = "info",
    detail: str = "",
) -> dict[str, Any]:
    """Add an open item. Items may be added until the handover closes;
    after acknowledgement they arrive already acknowledged."""
    handover = _handover_row(store, handover_code)
    if handover["status"] == "closed":
        raise ConflictError(f"handover {handover['code']} is closed")
    item_area = specs.check_member(area, specs.HANDOVER_AREAS, "handover area")
    item_severity = specs.check_member(severity, specs.HANDOVER_SEVERITIES, "severity")
    store.insert_audited(
        actor,
        "handover_item",
        clean_code(code, "item code"),
        f"{handover['code']} {item_area} {item_severity}",
        "handover_items",
        {
            "code": clean_code(code, "item code"),
            "handover_id": handover["id"],
            "area": item_area,
            "severity": item_severity,
            "title": clean_text(title, "item title"),
            "detail": detail.strip(),
            "status": "acknowledged" if handover["status"] == "acknowledged" else "open",
        },
        "handover item",
    )
    return get_handover(store, handover["code"])


def get_handover(store: Store, code: str) -> dict[str, Any]:
    handover = _handover_row(store, code)
    result = dict(handover)
    result["items"] = _items(store, handover["id"])
    result["open_items"] = [
        item["code"] for item in result["items"] if item["status"] in ("open", "acknowledged")
    ]
    result["urgent_open"] = [
        item["code"]
        for item in result["items"]
        if item["severity"] == "urgent" and item["status"] in ("open", "acknowledged")
    ]
    return result


def list_handovers(store: Store, status: str | None = None, shift_on: str | None = None) -> Rows:
    wanted = specs.check_member(status, specs.HANDOVER_STATUSES, "status") if status else None
    day = parse_date(shift_on, "shift on").isoformat() if shift_on else None
    return store.filtered(
        "SELECT code, shift_on, outgoing_shift, incoming_shift, "
        "outgoing_lead, incoming_lead, status FROM shift_handovers",
        [("status = ?", wanted), ("shift_on = ?", day)],
        "shift_on DESC, code",
    )
