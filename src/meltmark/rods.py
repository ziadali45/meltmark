"""Ladle stopper rods: heats served per rod against its
rated life, plug verdicts after each heat, and rods due
replacement before they fail open."""

from typing import Any

from meltmark import entities, specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, date_or_today, require_positive


def create_rod(
    store: Store,
    actor: str | None,
    code: str,
    material: str,
    rated_heats: int,
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one stopper rod into stock."""
    cleaned = clean_code(code, "rod code")
    checked = specs.check_member(material, specs.ROD_MATERIALS, "rod material")
    store.insert_audited(
        actor,
        "stopper_rod",
        cleaned,
        f"material={checked} rated_heats={rated_heats}",
        "stopper_rods",
        {
            "code": cleaned,
            "material": checked,
            "rated_heats": require_positive(rated_heats, "rated heats"),
            "cost_cents": cost_cents,
            "status": "in_stock",
            "notes": notes.strip(),
        },
        "stopper rod",
    )
    return get_rod(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "rod_heats", "rod_id", "heats", "used_on, code")
    for row in rows:
        row["heats_served"] = len(row["heats"])
        row["heats_remaining"] = int(row["rated_heats"]) - len(row["heats"])
        row["last_verdict"] = row["heats"][-1]["verdict"] if row["heats"] else None
        row["replacement_due"] = row["heats_remaining"] <= 0 or row["last_verdict"] in (
            "cracked",
            "failed",
        )
    return rows


get_rod = entities.code_getter("stopper_rods", "stopper rod", _decorate)
list_rods = entities.status_lister("stopper_rods", specs.ROD_STATUSES, _decorate, "code")


def record_heat(
    store: Store,
    actor: str | None,
    code: str,
    rod_code: str,
    heat_code: str,
    verdict: str,
    used_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one heat served; a cracked or failed plug
    retires the rod immediately."""
    cleaned = clean_code(code, "rod heat code")
    checked = specs.check_member(verdict, specs.ROD_VERDICTS, "rod verdict")
    rod = get_rod(store, rod_code)
    if rod["status"] == "retired":
        raise ValidationError(f"rod {rod['code']} is retired")
    store.insert_audited(
        actor,
        "rod_heat",
        cleaned,
        f"rod={rod['code']} heat={heat_code.strip()} verdict={checked}",
        "rod_heats",
        {
            "code": cleaned,
            "rod_id": rod["id"],
            "heat_code": heat_code.strip(),
            "verdict": checked,
            "used_on": date_or_today(used_on, "used date"),
            "notes": notes.strip(),
        },
        "rod heat",
    )
    target = "retired" if checked in ("cracked", "failed") else "installed"
    if rod["status"] != target:
        with store.audited(actor, "rod_status", "stopper_rod", str(rod["code"])) as entry:
            entry.detail = f"{rod['status']}->{target}"
            store.conn.execute(
                "UPDATE stopper_rods SET status = ? WHERE id = ?", (target, rod["id"])
            )
    return get_rod(store, str(rod["code"]))
