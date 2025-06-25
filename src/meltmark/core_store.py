"""Core storage: made cores waiting for moulding, their shelf
life and the humidity of the store they wait in.

Each store records a humidity ceiling and a shelf life. A batch
past its shelf life, or stored through a humidity breach, is
flagged before it can reach a mould with weakened binder."""

from datetime import date, timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, require_positive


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


def store_batch(
    store: Store,
    actor: str | None,
    code: str,
    store_code: str,
    part_number: str,
    quantity: int,
    stored_on: str | None = None,
) -> dict[str, Any]:
    """Store one batch of made cores; its expiry derives from
    the store's recorded shelf life."""
    cleaned = clean_code(code, "core batch code")
    require_positive(quantity, "quantity")
    day = date_or_today(stored_on, "stored on")
    with store.audited(actor, "core_batch", "core_store", store_code) as entry:
        row = core_store(store, store_code)
        entry.code = row["code"]
        if row["status"] != "open":
            raise ConflictError(f"core store {row['code']} is {row['status']}; batches closed")
        entry.detail = f"batch={cleaned} part={part_number.strip()} quantity={quantity}"
        store.insert_audited_row(
            entry,
            "core_batches",
            {
                "code": cleaned,
                "store_id": row["id"],
                "part_number": clean_text(part_number, "part number"),
                "quantity": quantity,
                "stored_on": day,
                "status": "stored",
            },
            "core batch",
            cleaned,
        )
    return core_store(store, store_code)


def set_batch_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Issue, bake or scrap one stored core batch. Issued and
    scrapped batches are terminal."""
    cleaned = clean_code(code, "core batch code")
    chosen = specs.check_member(status, specs.CORE_BATCH_STATUSES, "status")
    row = store.by_code(
        "SELECT b.*, s.code AS store_code FROM core_batches b "
        "JOIN core_stores s ON s.id = b.store_id WHERE b.code = ?",
        cleaned,
        "core batch",
        "batch code",
    )
    with store.audited(actor, "core_batch_status", "core_store", row["store_code"]) as entry:
        entry.code = row["store_code"]
        if row["status"] in ("issued", "scrapped") and chosen != row["status"]:
            raise ConflictError(f"core batch {cleaned} is {row['status']}; status is final")
        entry.detail = f"batch={cleaned} status {row['status']} -> {chosen}"
        store.conn.execute("UPDATE core_batches SET status = ? WHERE id = ?", (chosen, row["id"]))
    return core_store(store, str(row["store_code"]))


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    store_code: str,
    humidity_bp: int,
    temperature_c: int = 0,
    read_on: str | None = None,
) -> dict[str, Any]:
    """Record one humidity reading; the verdict derives from the
    store's recorded ceiling."""
    cleaned = clean_code(code, "core store reading code")
    if not 0 <= humidity_bp <= 10_000:
        raise ValidationError("humidity must be within 0..10000 bp")
    day = date_or_today(read_on, "read on")
    with store.audited(actor, "core_store_reading", "core_store", store_code) as entry:
        row = core_store(store, store_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"core store {row['code']} is retired; readings closed")
        verdict, flags = judge_humidity(row, humidity_bp)
        entry.detail = f"reading={cleaned} humidity_bp={humidity_bp} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "core_store_readings",
            {
                "code": cleaned,
                "store_id": row["id"],
                "read_on": day,
                "humidity_bp": humidity_bp,
                "temperature_c": temperature_c,
                "verdict": verdict,
            },
            "core store reading",
            cleaned,
        )
    result = core_store(store, store_code)
    result["recorded_reading"] = {"code": cleaned, "verdict": verdict, "flags": flags}
    return result


def set_store_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Open, close or retire one core store. A retired store is
    terminal."""
    chosen = specs.check_member(status, specs.CORE_STORE_STATUSES, "status")
    with store.audited(actor, "core_store_status", "core_store", code) as entry:
        row = core_store(store, code)
        entry.code = row["code"]
        if row["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"core store {row['code']} is retired; status is final")
        entry.detail = f"status {row['status']} -> {chosen}"
        store.conn.execute("UPDATE core_stores SET status = ? WHERE id = ?", (chosen, row["id"]))
    return core_store(store, code)


def core_store_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Stored quantity, expired batches and humidity action
    stores as of one date."""
    day = as_of_date(as_of)
    rows = core_stores(store, as_of=day.isoformat())
    return {
        "as_of": day.isoformat(),
        "stores": len(rows),
        "stored_quantity": sum(int(row["stored_quantity"]) for row in rows),
        "expired_batches": [
            {"store": row["code"], "batch": batch}
            for row in rows
            for batch in row["expired_batches"]
        ],
        "humidity_action": [
            row["code"] for row in rows if row["latest_verdict"] == "action_required"
        ],
    }
