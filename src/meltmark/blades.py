"""Cut-off saw blades: each blade earns its purchase price
back cut by cut, and sharpening buys more cuts until the
blade is scrapped. Cost per cut over the whole life, not
the sticker price, says which blade was cheap."""

from typing import Any

from meltmark import entities, specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def create_blade(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    diameter_mm: int,
    rated_cuts: int,
    teeth: int = 0,
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one saw blade with its rated cut life."""
    cleaned = clean_code(code, "blade code")
    checked_kind = specs.check_member(kind, specs.BLADE_KINDS, "blade kind")
    store.insert_audited(
        actor,
        "saw_blade",
        cleaned,
        f"kind={checked_kind} diameter_mm={diameter_mm}",
        "saw_blades",
        {
            "code": cleaned,
            "kind": checked_kind,
            "diameter_mm": require_positive(diameter_mm, "diameter"),
            "teeth": teeth,
            "rated_cuts": require_positive(rated_cuts, "rated cuts"),
            "cost_cents": cost_cents,
            "status": "spare",
            "notes": notes.strip(),
        },
        "saw blade",
    )
    return get_blade(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "blade_cuts", "blade_id", "cut_log", "cut_on, code")
    store.attach_children(rows, "blade_events", "blade_id", "events", "event_on, code")
    for row in rows:
        cuts = sum(int(entry["cuts"]) for entry in row["cut_log"])
        sharpenings = sum(1 for event in row["events"] if event["event"] == "sharpen")
        upkeep = sum(int(event["cost_cents"]) for event in row["events"])
        row["cuts_done"] = cuts
        row["sharpenings"] = sharpenings
        row["upkeep_cents"] = upkeep
        row["life_used_bp"] = cuts * 10_000 // int(row["rated_cuts"])
        row["cuts_remaining"] = max(int(row["rated_cuts"]) - cuts, 0)
        row["cost_per_cut_milli_cents"] = (
            (int(row["cost_cents"]) + upkeep) * 1000 // cuts if cuts else None
        )
        row["cuts_per_sharpening"] = cuts // (sharpenings + 1)
        row["over_rated_life"] = cuts > int(row["rated_cuts"])
    return rows


get_blade = entities.code_getter("saw_blades", "saw blade", _decorate)
list_blades = entities.status_lister("saw_blades", specs.BLADE_STATUSES, _decorate, "code")


def set_blade_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a blade between use, sharpening, spare and scrap.
    A scrapped blade stays scrapped."""
    cleaned = clean_code(code, "blade code")
    checked = specs.check_member(status, specs.BLADE_STATUSES, "blade status")
    with store.audited(actor, "blade_status", "saw_blade", cleaned) as entry:
        row = store.by_code(
            "SELECT * FROM saw_blades WHERE code = ?", cleaned, "saw blade", "blade code"
        )
        entry.code = row["code"]
        if row["status"] == "scrapped" and checked != "scrapped":
            raise ValidationError(f"blade {row['code']} is scrapped and cannot return")
        entry.detail = f"{row['status']}->{checked}"
        store.conn.execute("UPDATE saw_blades SET status = ? WHERE id = ?", (checked, row["id"]))
    return get_blade(store, cleaned)


def record_cuts(
    store: Store,
    actor: str | None,
    code: str,
    blade_code: str,
    part_code: str,
    cuts: int,
    material: str = "",
    cut_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Log a batch of cuts against a blade in use or spare;
    a scrapped or sharpening blade cuts nothing."""
    cleaned = clean_code(code, "cut log code")
    blade = get_blade(store, blade_code)
    if blade["status"] in ("scrapped", "sharpening"):
        raise ValidationError(f"blade {blade['code']} is {blade['status']} and cannot cut")
    store.insert_audited(
        actor,
        "blade_cuts",
        cleaned,
        f"blade={blade['code']} cuts={cuts}",
        "blade_cuts",
        {
            "code": cleaned,
            "blade_id": blade["id"],
            "part_code": clean_text(part_code, "part code"),
            "cuts": require_positive(cuts, "cuts"),
            "material": material.strip(),
            "cut_on": date_or_today(cut_on, "cut date"),
            "notes": notes.strip(),
        },
        "blade cut log",
    )
    return get_blade(store, str(blade["code"]))


def record_event(
    store: Store,
    actor: str | None,
    code: str,
    blade_code: str,
    event: str,
    cost_cents: int = 0,
    event_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record sharpening, repair or inspection. Sharpening a
    scrapped blade is refused; a sharpened blade returns to
    spare ready for the saw."""
    cleaned = clean_code(code, "blade event code")
    checked = specs.check_member(event, specs.BLADE_EVENTS, "blade event")
    blade = get_blade(store, blade_code)
    if blade["status"] == "scrapped":
        raise ValidationError(f"blade {blade['code']} is scrapped")
    store.insert_audited(
        actor,
        "blade_event",
        cleaned,
        f"blade={blade['code']} event={checked}",
        "blade_events",
        {
            "code": cleaned,
            "blade_id": blade["id"],
            "event": checked,
            "cost_cents": cost_cents,
            "event_on": date_or_today(event_on, "event date"),
            "notes": notes.strip(),
        },
        "blade event",
    )
    if checked == "sharpen" and blade["status"] == "sharpening":
        with store.audited(actor, "blade_status", "saw_blade", str(blade["code"])) as entry:
            entry.detail = "sharpening->spare"
            store.conn.execute(
                "UPDATE saw_blades SET status = 'spare' WHERE id = ?", (blade["id"],)
            )
    return get_blade(store, str(blade["code"]))


def report(store: Store) -> dict[str, Any]:
    """Blade fleet: status census, cuts and cost per cut by
    kind, blades past rated life and nearing it."""
    blades = list_blades(store)
    by_status = {
        status: sum(1 for blade in blades if blade["status"] == status)
        for status in specs.BLADE_STATUSES
    }
    by_kind: dict[str, dict[str, Any]] = {}
    for kind in specs.BLADE_KINDS:
        group = [blade for blade in blades if blade["kind"] == kind]
        cuts = sum(int(blade["cuts_done"]) for blade in group)
        spent = sum(int(blade["cost_cents"]) + int(blade["upkeep_cents"]) for blade in group)
        by_kind[kind] = {
            "blades": len(group),
            "cuts_done": cuts,
            "cost_per_cut_milli_cents": spent * 1000 // cuts if cuts else None,
        }
    return {
        "blades": len(blades),
        "by_status": by_status,
        "by_kind": by_kind,
        "total_cuts": sum(int(blade["cuts_done"]) for blade in blades),
        "over_rated_life": [blade["code"] for blade in blades if blade["over_rated_life"]],
        "nearing_rated_life": [
            blade["code"]
            for blade in blades
            if not blade["over_rated_life"]
            and int(blade["life_used_bp"]) >= 8000
            and blade["status"] != "scrapped"
        ],
    }
