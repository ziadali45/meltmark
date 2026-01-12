"""Moulding flasks: cope and drag boxes that carry sand
moulds through the line. A flask earns its cost back use
by use; repairs and inspections are the upkeep that keeps
moulds closing square and castings free of mismatch."""

from typing import Any

from meltmark import entities, specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive

INSPECTION_USE_INTERVAL = 250


def create_flask(
    store: Store,
    actor: str | None,
    code: str,
    material: str,
    length_mm: int,
    width_mm: int,
    depth_mm: int,
    rated_uses: int,
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one moulding flask with its rated use life."""
    cleaned = clean_code(code, "flask code")
    checked = specs.check_member(material, specs.FLASK_MATERIALS, "flask material")
    store.insert_audited(
        actor,
        "moulding_flask",
        cleaned,
        f"material={checked} size={length_mm}x{width_mm}x{depth_mm}",
        "moulding_flasks",
        {
            "code": cleaned,
            "material": checked,
            "length_mm": require_positive(length_mm, "length"),
            "width_mm": require_positive(width_mm, "width"),
            "depth_mm": require_positive(depth_mm, "depth"),
            "rated_uses": require_positive(rated_uses, "rated uses"),
            "cost_cents": cost_cents,
            "status": "spare",
            "notes": notes.strip(),
        },
        "moulding flask",
    )
    return get_flask(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "flask_uses", "flask_id", "use_log", "used_on, code")
    store.attach_children(rows, "flask_events", "flask_id", "events", "event_on, code")
    for row in rows:
        uses = sum(int(entry["uses"]) for entry in row["use_log"])
        inspections = [e for e in row["events"] if e["event"] == "inspect"]
        upkeep = sum(int(event["cost_cents"]) for event in row["events"])
        row["uses_done"] = uses
        row["inspections"] = len(inspections)
        row["upkeep_cents"] = upkeep
        row["life_used_bp"] = uses * 10_000 // int(row["rated_uses"])
        row["uses_remaining"] = max(int(row["rated_uses"]) - uses, 0)
        row["cost_per_use_milli_cents"] = (
            (int(row["cost_cents"]) + upkeep) * 1000 // uses if uses else None
        )
        row["inspection_due"] = uses >= (len(inspections) + 1) * INSPECTION_USE_INTERVAL
        row["over_rated_life"] = uses > int(row["rated_uses"])
        row["footprint_mm2"] = int(row["length_mm"]) * int(row["width_mm"])
    return rows


get_flask = entities.code_getter("moulding_flasks", "moulding flask", _decorate)
list_flasks = entities.status_lister("moulding_flasks", specs.FLASK_STATUSES, _decorate, "code")


def set_flask_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a flask between use, spare, repair and retired.
    A retired flask stays retired."""
    cleaned = clean_code(code, "flask code")
    checked = specs.check_member(status, specs.FLASK_STATUSES, "flask status")
    with store.audited(actor, "flask_status", "moulding_flask", cleaned) as entry:
        row = store.by_code(
            "SELECT * FROM moulding_flasks WHERE code = ?",
            cleaned,
            "moulding flask",
            "flask code",
        )
        entry.code = row["code"]
        if row["status"] == "retired" and checked != "retired":
            raise ValidationError(f"flask {row['code']} is retired and cannot return")
        entry.detail = f"{row['status']}->{checked}"
        store.conn.execute(
            "UPDATE moulding_flasks SET status = ? WHERE id = ?", (checked, row["id"])
        )
    return get_flask(store, cleaned)


def record_uses(
    store: Store,
    actor: str | None,
    code: str,
    flask_code: str,
    mould_code: str,
    uses: int,
    used_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Log moulding cycles against a flask; a retired or
    repairing flask moulds nothing."""
    cleaned = clean_code(code, "flask use code")
    flask = get_flask(store, flask_code)
    if flask["status"] in ("retired", "repair"):
        raise ValidationError(f"flask {flask['code']} is {flask['status']} and cannot mould")
    store.insert_audited(
        actor,
        "flask_uses",
        cleaned,
        f"flask={flask['code']} uses={uses}",
        "flask_uses",
        {
            "code": cleaned,
            "flask_id": flask["id"],
            "mould_code": clean_text(mould_code, "mould code"),
            "uses": require_positive(uses, "uses"),
            "used_on": date_or_today(used_on, "used date"),
            "notes": notes.strip(),
        },
        "flask use log",
    )
    return get_flask(store, str(flask["code"]))


def record_event(
    store: Store,
    actor: str | None,
    code: str,
    flask_code: str,
    event: str,
    cost_cents: int = 0,
    event_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record inspection or repair work on a flask."""
    cleaned = clean_code(code, "flask event code")
    checked = specs.check_member(event, specs.FLASK_EVENTS, "flask event")
    flask = get_flask(store, flask_code)
    if flask["status"] == "retired":
        raise ValidationError(f"flask {flask['code']} is retired")
    store.insert_audited(
        actor,
        "flask_event",
        cleaned,
        f"flask={flask['code']} event={checked}",
        "flask_events",
        {
            "code": cleaned,
            "flask_id": flask["id"],
            "event": checked,
            "cost_cents": cost_cents,
            "event_on": date_or_today(event_on, "event date"),
            "notes": notes.strip(),
        },
        "flask event",
    )
    return get_flask(store, str(flask["code"]))


def report(store: Store) -> dict[str, Any]:
    """Flask fleet: status census, uses and cost per use by
    material, inspection-due and over-life flasks."""
    flasks = list_flasks(store)
    by_status = {
        status: sum(1 for flask in flasks if flask["status"] == status)
        for status in specs.FLASK_STATUSES
    }
    by_material: dict[str, dict[str, Any]] = {}
    for material in specs.FLASK_MATERIALS:
        group = [flask for flask in flasks if flask["material"] == material]
        uses = sum(int(flask["uses_done"]) for flask in group)
        spent = sum(int(flask["cost_cents"]) + int(flask["upkeep_cents"]) for flask in group)
        by_material[material] = {
            "flasks": len(group),
            "uses_done": uses,
            "cost_per_use_milli_cents": spent * 1000 // uses if uses else None,
        }
    return {
        "flasks": len(flasks),
        "by_status": by_status,
        "by_material": by_material,
        "total_uses": sum(int(flask["uses_done"]) for flask in flasks),
        "inspection_due": [
            flask["code"]
            for flask in flasks
            if flask["inspection_due"] and flask["status"] != "retired"
        ],
        "over_rated_life": [flask["code"] for flask in flasks if flask["over_rated_life"]],
    }
