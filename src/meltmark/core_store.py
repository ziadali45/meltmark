"""Core storage: made cores waiting for moulding, their shelf
life and the humidity of the store they wait in.

Each store records a humidity ceiling and a shelf life. A batch
past its shelf life, or stored through a humidity breach, is
flagged before it can reach a mould with weakened binder."""

from datetime import date, timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, require_positive


def register_store(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    humidity_max_bp: int = 6000,
    shelf_life_days: int = 14,
    notes: str = "",
) -> dict[str, Any]:
    """Register one core store with humidity and shelf-life
    limits."""
    cleaned = clean_code(code, "core store code")
    if not 0 < humidity_max_bp <= 10_000:
        raise ValidationError("humidity ceiling must be within 1..10000 bp")
    require_positive(shelf_life_days, "shelf life days")
    store.insert_audited(
        actor,
        "core_store",
        cleaned,
        f"humidity_max_bp={humidity_max_bp} shelf_life_days={shelf_life_days}",
        "core_stores",
        {
            "code": cleaned,
            "name": clean_text(name, "store name"),
            "status": "open",
            "humidity_max_bp": humidity_max_bp,
            "shelf_life_days": shelf_life_days,
            "notes": notes.strip(),
        },
        "core store",
    )
    return core_store(store, cleaned)


def _with_batches(store: Store, rows: Rows, as_of: date) -> Rows:
    store.attach_children(rows, "core_batches", "store_id", "batches", "stored_on, code")
    store.attach_children(rows, "core_store_readings", "store_id", "readings", "read_on, code")
    for row in rows:
        shelf = int(row["shelf_life_days"])
        expired = []
        stored_quantity = 0
        for batch in row["batches"]:
            stored = date.fromisoformat(str(batch["stored_on"]))
            batch["age_days"] = (as_of - stored).days
            batch["expires_on"] = (stored + timedelta(days=shelf)).isoformat()
            batch["expired"] = batch["status"] == "stored" and batch["age_days"] > shelf
            if batch["status"] == "stored":
                stored_quantity += int(batch["quantity"])
            if batch["expired"]:
                expired.append(batch["code"])
        readings = row["readings"]
        latest = readings[-1] if readings else None
        row["stored_quantity"] = stored_quantity
        row["expired_batches"] = expired
        row["latest_humidity_bp"] = latest["humidity_bp"] if latest else None
        row["latest_verdict"] = latest["verdict"] if latest else None
    return rows


def core_store(store: Store, code: str, as_of: str | None = None) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM core_stores WHERE code = ?", code, "core store", "store code"
    )
    return _with_batches(store, [row], as_of_date(as_of))[0]


def core_stores(store: Store, status: str | None = None, as_of: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM core_stores",
        [specs.member_filter("status = ?", status, specs.CORE_STORE_STATUSES, "status")],
        "code",
    )
    return _with_batches(store, rows, as_of_date(as_of))


def judge_humidity(row: dict[str, Any], humidity_bp: int) -> tuple[str, list[str]]:
    """Verdict for one humidity reading against the ceiling."""
    ceiling = int(row["humidity_max_bp"])
    if humidity_bp > ceiling:
        return "action_required", ["humidity"]
    if humidity_bp > ceiling * 9 // 10:
        return "watch", ["humidity_watch"]
    return "within", []
