"""Quench systems: oil, water and polymer baths for heat
treatment of castings.

Each tank records its temperature window, concentration window
and minimum agitation. A bath test is judged against those
recorded limits, and a quench load records part mass and entry
temperature against bath volume, so an overloaded bath that
cannot hold severity is visible before hardness results drift."""

from datetime import date, timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive


def create_tank(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    medium: str,
    volume_litres: int,
    temp_min_c: int = 40,
    temp_max_c: int = 80,
    concentration_min_bp: int = 0,
    concentration_max_bp: int = 10_000,
    agitation_min_litres_min: int = 0,
    test_interval_days: int = 7,
    notes: str = "",
) -> dict[str, Any]:
    """Register one quench tank with its bath limits."""
    cleaned = clean_code(code, "quench tank code")
    chosen = specs.check_member(medium, specs.QUENCH_MEDIA, "quench medium")
    require_positive(volume_litres, "volume litres")
    if not 0 <= temp_min_c < temp_max_c <= 300:
        raise ValidationError(
            f"temperature window must satisfy 0 <= min < max <= 300 C, "
            f"got {temp_min_c}..{temp_max_c}"
        )
    if not 0 <= concentration_min_bp <= concentration_max_bp <= 10_000:
        raise ValidationError(
            f"concentration window must lie in 0..10000 bp, "
            f"got {concentration_min_bp}..{concentration_max_bp}"
        )
    if agitation_min_litres_min < 0:
        raise ValidationError("agitation minimum must not be negative")
    require_positive(test_interval_days, "test interval days")
    store.insert_audited(
        actor,
        "quench_tank",
        cleaned,
        f"medium={chosen} volume_litres={volume_litres}",
        "quench_tanks",
        {
            "code": cleaned,
            "name": clean_text(name, "tank name"),
            "medium": chosen,
            "volume_litres": volume_litres,
            "status": "in_service",
            "temp_min_c": temp_min_c,
            "temp_max_c": temp_max_c,
            "concentration_min_bp": concentration_min_bp,
            "concentration_max_bp": concentration_max_bp,
            "agitation_min_litres_min": agitation_min_litres_min,
            "test_interval_days": test_interval_days,
            "notes": notes.strip(),
        },
        "quench tank",
    )
    return get_tank(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "quench_tests", "tank_id", "tests", "tested_on, code")
    store.attach_children(rows, "quench_loads", "tank_id", "loads", "loaded_on, code")
    for row in rows:
        tests = row["tests"]
        latest = tests[-1] if tests else None
        row["test_count"] = len(tests)
        row["latest_verdict"] = latest["verdict"] if latest else None
        row["next_test_due_on"] = (
            (
                date.fromisoformat(str(latest["tested_on"]))
                + timedelta(days=int(row["test_interval_days"]))
            ).isoformat()
            if latest
            else None
        )
        row["load_count"] = len(row["loads"])
        row["loaded_mass_kg"] = sum(int(load["mass_kg"]) for load in row["loads"])
    return rows


def get_tank(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM quench_tanks WHERE code = ?", code, "quench tank", "quench tank code"
    )
    return _decorate(store, [row])[0]


def list_tanks(store: Store, medium: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM quench_tanks",
        [
            specs.member_filter("medium = ?", medium, specs.QUENCH_MEDIA, "medium"),
            specs.member_filter("status = ?", status, specs.QUENCH_TANK_STATUSES, "status"),
        ],
        "code",
    )
    return _decorate(store, rows)
