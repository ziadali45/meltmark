"""Cooling water systems: towers and closed loops serving furnace
coils, quench tanks and hydraulic power units.

Each system records its own chemistry limits. A water test derives
cycles of concentration from circulating over makeup conductivity
and is judged against those recorded limits, so a verdict never
rests on a hand-stated ratio. Treatments (biocide, inhibitor,
blowdown and the rest) are recorded with quantity and cost, and
the report ties overdue tests, action verdicts and treatment
spend together per system."""

from datetime import date, timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive


def create_system(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    volume_litres: int,
    serves: str = "",
    flow_litres_min: int = 0,
    ph_min_milli: int = 7000,
    ph_max_milli: int = 9000,
    conductivity_max_us: int = 2500,
    hardness_max_mg_l: int = 300,
    cycles_max_milli: int = 4000,
    test_interval_days: int = 7,
    notes: str = "",
) -> dict[str, Any]:
    """Register one cooling system with its chemistry limits."""
    cleaned = clean_code(code, "cooling system code")
    chosen = specs.check_member(kind, specs.COOLING_SYSTEM_KINDS, "cooling system kind")
    require_positive(volume_litres, "volume litres")
    if flow_litres_min < 0:
        raise ValidationError(f"flow must not be negative, got {flow_litres_min}")
    if not 0 < ph_min_milli < ph_max_milli <= 14_000:
        raise ValidationError(
            f"pH window must satisfy 0 < min < max <= 14000 milli, "
            f"got {ph_min_milli}..{ph_max_milli}"
        )
    require_positive(conductivity_max_us, "conductivity limit")
    require_positive(hardness_max_mg_l, "hardness limit")
    if cycles_max_milli < 1000:
        raise ValidationError(f"cycles limit must be at least 1000 milli, got {cycles_max_milli}")
    require_positive(test_interval_days, "test interval days")
    store.insert_audited(
        actor,
        "cooling_system",
        cleaned,
        f"kind={chosen} volume_litres={volume_litres}",
        "cooling_systems",
        {
            "code": cleaned,
            "name": clean_text(name, "system name"),
            "kind": chosen,
            "serves": serves.strip(),
            "volume_litres": volume_litres,
            "flow_litres_min": flow_litres_min,
            "status": "active",
            "ph_min_milli": ph_min_milli,
            "ph_max_milli": ph_max_milli,
            "conductivity_max_us": conductivity_max_us,
            "hardness_max_mg_l": hardness_max_mg_l,
            "cycles_max_milli": cycles_max_milli,
            "test_interval_days": test_interval_days,
            "notes": notes.strip(),
        },
        "cooling system",
    )
    return get_system(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "water_tests", "system_id", "tests", "tested_on, code")
    store.attach_children(rows, "water_treatments", "system_id", "treatments", "treated_on, code")
    for row in rows:
        tests = row["tests"]
        latest = tests[-1] if tests else None
        row["test_count"] = len(tests)
        row["latest_verdict"] = latest["verdict"] if latest else None
        row["latest_tested_on"] = latest["tested_on"] if latest else None
        row["next_test_due_on"] = (
            (
                date.fromisoformat(str(latest["tested_on"]))
                + timedelta(days=int(row["test_interval_days"]))
            ).isoformat()
            if latest
            else None
        )
        row["treatment_count"] = len(row["treatments"])
        row["treatment_cost_cents"] = sum(int(t["cost_cents"]) for t in row["treatments"])
    return rows


def get_system(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM cooling_systems WHERE code = ?",
        code,
        "cooling system",
        "cooling system code",
    )
    return _decorate(store, [row])[0]


def list_systems(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM cooling_systems",
        [
            specs.member_filter("kind = ?", kind, specs.COOLING_SYSTEM_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.COOLING_SYSTEM_STATUSES, "status"),
        ],
        "code",
    )
    return _decorate(store, rows)
