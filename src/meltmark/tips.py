"""Disposable thermocouple tips: one immersion reading per
tip, verdicts tracked per batch so a failing batch is
visible before it misleads a pour decision."""

from typing import Any

from meltmark import entities, specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, date_or_today


def create_tip(
    store: Store,
    actor: str | None,
    code: str,
    tip_type: str,
    batch: str = "",
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one thermocouple tip into stock."""
    cleaned = clean_code(code, "tip code")
    checked = specs.check_member(tip_type, specs.TIP_TYPES, "tip type")
    store.insert_audited(
        actor,
        "thermocouple_tip",
        cleaned,
        f"type={checked} batch={batch.strip()}",
        "thermocouple_tips",
        {
            "code": cleaned,
            "tip_type": checked,
            "batch": batch.strip(),
            "cost_cents": cost_cents,
            "status": "in_stock",
            "notes": notes.strip(),
        },
        "thermocouple tip",
    )
    return get_tip(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "tip_readings", "tip_id", "readings", "read_on, code")
    for row in rows:
        row["reading"] = row["readings"][-1] if row["readings"] else None
    return rows


get_tip = entities.code_getter("thermocouple_tips", "thermocouple tip", _decorate)
list_tips = entities.status_lister("thermocouple_tips", specs.TIP_STATUSES, _decorate, "code")


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    tip_code: str,
    heat_code: str,
    reading_c: int,
    verdict: str,
    read_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Consume one tip on a heat reading."""
    cleaned = clean_code(code, "tip reading code")
    checked = specs.check_member(verdict, specs.TIP_VERDICTS, "tip verdict")
    tip = get_tip(store, tip_code)
    if tip["status"] != "in_stock":
        raise ValidationError(f"tip {tip['code']} is {tip['status']}, not in stock")
    store.insert_audited(
        actor,
        "tip_reading",
        cleaned,
        f"tip={tip['code']} heat={heat_code.strip()} verdict={checked}",
        "tip_readings",
        {
            "code": cleaned,
            "tip_id": tip["id"],
            "heat_code": heat_code.strip(),
            "reading_c": reading_c,
            "verdict": checked,
            "read_on": date_or_today(read_on, "read date"),
            "notes": notes.strip(),
        },
        "tip reading",
    )
    with store.audited(actor, "tip_status", "thermocouple_tip", str(tip["code"])) as entry:
        entry.detail = "in_stock->used"
        store.conn.execute(
            "UPDATE thermocouple_tips SET status = 'used' WHERE id = ?", (tip["id"],)
        )
    return get_tip(store, str(tip["code"]))
