"""Pattern-store climate: humidity and temperature bands that
keep wooden patterns stable.

Each reading is judged against its zone band at record time:
inside is in band, just outside is watch, further out is an
excursion. Zones with no recent reading are overdue, because
an unmeasured store is not a controlled one."""

from typing import Any

from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    date_or_today,
    due_after,
    overdue_entry,
)


def create_zone(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    humidity_min_bp: int = 4000,
    humidity_max_bp: int = 6000,
    temp_min_c: int = 10,
    temp_max_c: int = 25,
    reading_interval_days: int = 7,
    notes: str = "",
) -> dict[str, Any]:
    """Register one climate-controlled storage zone."""
    cleaned = clean_code(code, "zone code")
    if not 0 <= humidity_min_bp < humidity_max_bp <= 10000:
        raise ValidationError("humidity band must be a rising range within 0-10000 bp")
    if temp_min_c >= temp_max_c or reading_interval_days <= 0:
        raise ValidationError("temperature band must rise and interval be positive")
    store.insert_audited(
        actor,
        "climate_zone",
        cleaned,
        f"name={name.strip()} humidity={humidity_min_bp}-{humidity_max_bp}bp",
        "climate_zones",
        {
            "code": cleaned,
            "name": clean_text(name, "zone name"),
            "humidity_min_bp": humidity_min_bp,
            "humidity_max_bp": humidity_max_bp,
            "temp_min_c": temp_min_c,
            "temp_max_c": temp_max_c,
            "reading_interval_days": reading_interval_days,
            "notes": notes.strip(),
        },
        "climate zone",
    )
    return get_zone(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "climate_readings", "zone_id", "readings", "read_on, code")
    for row in rows:
        readings = row["readings"]
        latest = readings[-1] if readings else None
        row["readings_count"] = len(readings)
        row["latest_verdict"] = latest["verdict"] if latest else None
        row["latest_on"] = latest["read_on"] if latest else None
        row["excursions"] = sum(1 for r in readings if r["verdict"] == "excursion")
    return rows


def get_zone(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM climate_zones WHERE code = ?", code, "zone", "zone code")
    return _decorate(store, [row])[0]


def list_zones(store: Store) -> Rows:
    rows = store.filtered("SELECT * FROM climate_zones", [], "name, code")
    return _decorate(store, rows)


def _verdict(zone: dict[str, Any], humidity_bp: int, temp_c: int) -> str:
    humidity_out = max(
        int(zone["humidity_min_bp"]) - humidity_bp,
        humidity_bp - int(zone["humidity_max_bp"]),
        0,
    )
    temp_out = max(int(zone["temp_min_c"]) - temp_c, temp_c - int(zone["temp_max_c"]), 0)
    if humidity_out == 0 and temp_out == 0:
        return "in_band"
    if humidity_out <= 500 and temp_out <= 2:
        return "watch"
    return "excursion"


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    zone_code: str,
    humidity_bp: int,
    temp_c: int,
    read_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one humidity and temperature reading."""
    if not 0 <= humidity_bp <= 10000:
        raise ValidationError("humidity must be within 0-10000 bp")
    zone = get_zone(store, zone_code)
    verdict = _verdict(zone, humidity_bp, temp_c)
    store.insert_audited(
        actor,
        "climate_reading",
        clean_code(code, "reading code"),
        f"zone={zone['code']} humidity_bp={humidity_bp} verdict={verdict}",
        "climate_readings",
        {
            "code": clean_code(code, "reading code"),
            "zone_id": zone["id"],
            "humidity_bp": humidity_bp,
            "temp_c": temp_c,
            "verdict": verdict,
            "read_on": date_or_today(read_on, "reading date"),
            "notes": notes.strip(),
        },
        "climate reading",
    )
    return get_zone(store, str(zone["code"]))


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Excursions, watch zones and overdue readings."""
    today = as_of_date(as_of)
    zones = list_zones(store)
    overdue = []
    for zone in zones:
        if zone["latest_on"] is None:
            continue
        due = due_after(str(zone["latest_on"]), int(zone["reading_interval_days"]))
        if due < today.isoformat():
            overdue.append(overdue_entry(str(zone["code"]), due, today))
    return {
        "zones": len(zones),
        "excursions": [
            {"code": z["code"], "excursions": z["excursions"]}
            for z in zones
            if z["latest_verdict"] == "excursion"
        ],
        "watch": [z["code"] for z in zones if z["latest_verdict"] == "watch"],
        "never_read": [z["code"] for z in zones if z["latest_on"] is None],
        "overdue": overdue,
    }
