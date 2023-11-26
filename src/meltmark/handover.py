"""Shift handover: what one shift leaves for the next. Items carry an
area and severity; the incoming lead acknowledges the handover, each
item is resolved with a note or carried into the next handover by
name, and closing refuses while anything is still open."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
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


def acknowledge_handover(
    store: Store, actor: str | None, code: str, incoming_lead: str
) -> dict[str, Any]:
    """The incoming lead takes ownership: open items become
    acknowledged, so nothing sits unseen between shifts."""
    handover = _handover_row(store, code)
    if handover["status"] != "open":
        raise ConflictError(f"handover {handover['code']} is {handover['status']}")
    lead = clean_text(incoming_lead, "incoming lead")
    with store.audited(actor, "acknowledge_handover", "shift_handover", handover["code"]) as entry:
        store.conn.execute(
            "UPDATE shift_handovers SET status = 'acknowledged', "
            "incoming_lead = ?, acknowledged_on = ? WHERE id = ?",
            (lead, utc_now()[:10], handover["id"]),
        )
        store.conn.execute(
            "UPDATE handover_items SET status = 'acknowledged' "
            "WHERE handover_id = ? AND status = 'open'",
            (handover["id"],),
        )
        entry.detail = f"acknowledged by {lead}"
    return get_handover(store, handover["code"])


def _item_row(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM handover_items WHERE code = ?",
        clean_code(code, "item code"),
        "handover item",
        "item code",
    )


def resolve_item(store: Store, actor: str | None, code: str, resolution: str) -> dict[str, Any]:
    item = _item_row(store, code)
    if item["status"] in ("resolved", "carried"):
        raise ConflictError(f"item {item['code']} is already {item['status']}")
    with store.audited(actor, "resolve_item", "handover_item", item["code"]) as entry:
        store.conn.execute(
            "UPDATE handover_items SET status = 'resolved', resolution = ? WHERE id = ?",
            (clean_text(resolution, "resolution"), item["id"]),
        )
        entry.detail = "resolved"
    handover = store.rows("SELECT code FROM shift_handovers WHERE id = ?", (item["handover_id"],))[
        0
    ]
    return get_handover(store, handover["code"])


def carry_item(
    store: Store, actor: str | None, code: str, target_handover_code: str
) -> dict[str, Any]:
    """Carry an unresolved item into a named later handover as a fresh
    item there; the original records where it went."""
    item = _item_row(store, code)
    if item["status"] in ("resolved", "carried"):
        raise ConflictError(f"item {item['code']} is already {item['status']}")
    target = _handover_row(store, target_handover_code)
    if target["status"] == "closed":
        raise ConflictError(f"handover {target['code']} is closed")
    if target["id"] == item["handover_id"]:
        raise ValidationError("an item cannot be carried into its own handover")
    with store.audited(actor, "carry_item", "handover_item", item["code"]) as entry:
        store.conn.execute(
            "UPDATE handover_items SET status = 'carried', carried_to_code = ? WHERE id = ?",
            (target["code"], item["id"]),
        )
        store.insert_audited_row(
            entry,
            "handover_items",
            {
                "code": f"{item['code']}-C{target['id']}",
                "handover_id": target["id"],
                "area": item["area"],
                "severity": item["severity"],
                "title": item["title"],
                "detail": item["detail"],
                "status": "acknowledged" if target["status"] == "acknowledged" else "open",
            },
            "handover item",
            item["code"],
        )
        entry.detail = f"carried to {target['code']}"
    return get_handover(store, target["code"])


def close_handover(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Close only when every item is resolved or carried; an
    unacknowledged handover cannot close at all."""
    handover = _handover_row(store, code)
    if handover["status"] == "open":
        raise ConflictError(f"handover {handover['code']} was never acknowledged")
    if handover["status"] == "closed":
        raise ConflictError(f"handover {handover['code']} is already closed")
    open_items = [
        item["code"]
        for item in _items(store, handover["id"])
        if item["status"] in ("open", "acknowledged")
    ]
    if open_items:
        raise ConflictError(f"handover {handover['code']} still has open items: {open_items}")
    with store.audited(actor, "close_handover", "shift_handover", handover["code"]) as entry:
        store.conn.execute(
            "UPDATE shift_handovers SET status = 'closed', closed_on = ? WHERE id = ?",
            (utc_now()[:10], handover["id"]),
        )
        entry.detail = "closed"
    return get_handover(store, handover["code"])


def handover_report(store: Store, *, as_of: str | None = None) -> dict[str, Any]:
    """Unclosed handovers, urgent items still open anywhere, and items
    carried more than once — the ones nobody is finishing."""
    day = parse_date(as_of, "as of") if as_of else None
    today = day.isoformat() if day else utc_now()[:10]
    unclosed = store.rows(
        "SELECT code, shift_on, outgoing_shift, incoming_shift, status "
        "FROM shift_handovers WHERE status != 'closed' ORDER BY shift_on, code"
    )
    urgent = store.rows(
        "SELECT i.code, i.area, i.title, h.code AS handover_code "
        "FROM handover_items i JOIN shift_handovers h ON h.id = i.handover_id "
        "WHERE i.severity = 'urgent' AND i.status IN ('open', 'acknowledged') "
        "ORDER BY h.shift_on, i.id"
    )
    carried = store.rows(
        "SELECT title, COUNT(*) AS times_carried FROM handover_items "
        "WHERE status = 'carried' GROUP BY title HAVING COUNT(*) > 1 "
        "ORDER BY times_carried DESC, title"
    )
    return {
        "as_of": today,
        "unclosed_handovers": unclosed,
        "urgent_open_items": urgent,
        "repeatedly_carried": carried,
    }
