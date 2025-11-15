"""Paint booths: face velocity captures overspray, filter
pressure drop shows loading.

A reading passes when velocity holds at least ninety percent
of design and pressure stays under the limit; either failing
hard is a fail, either marginal is watch. Filter changes are
priced so booth running cost is visible per booth."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today


def create_booth(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    design_velocity_milli: int = 500,
    max_pressure_pa: int = 250,
    notes: str = "",
) -> dict[str, Any]:
    """Register one paint booth with its design airflow."""
    cleaned = clean_code(code, "booth code")
    if design_velocity_milli <= 0 or max_pressure_pa <= 0:
        raise ValidationError("design velocity and pressure limit must be positive")
    store.insert_audited(
        actor,
        "paint_booth",
        cleaned,
        f"name={name.strip()} velocity_milli={design_velocity_milli}",
        "paint_booths",
        {
            "code": cleaned,
            "name": clean_text(name, "booth name"),
            "design_velocity_milli": design_velocity_milli,
            "max_pressure_pa": max_pressure_pa,
            "status": "running",
            "notes": notes.strip(),
        },
        "paint booth",
    )
    return get_booth(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "booth_readings", "booth_id", "readings", "read_on, code")
    store.attach_children(
        rows, "booth_filter_changes", "booth_id", "filter_changes", "changed_on, code"
    )
    for row in rows:
        readings = row["readings"]
        latest = readings[-1] if readings else None
        changes = row["filter_changes"]
        row["readings_count"] = len(readings)
        row["latest_verdict"] = latest["verdict"] if latest else None
        row["latest_on"] = latest["read_on"] if latest else None
        row["filter_changes_count"] = len(changes)
        row["filter_cost_cents"] = sum(int(c["cost_cents"]) for c in changes)
        row["last_filter_on"] = changes[-1]["changed_on"] if changes else None
    return rows


def get_booth(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM paint_booths WHERE code = ?", code, "booth", "booth code")
    return _decorate(store, [row])[0]


def list_booths(store: Store, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM paint_booths",
        [specs.member_filter("status = ?", status, specs.BOOTH_STATUSES, "status")],
        "name, code",
    )
    return _decorate(store, rows)


# Running, maintenance, retired; retired is terminal.
set_booth_status = transitions.status_setter(
    "paint_booth", "paint_booths", "booth", get_booth,
    specs.BOOTH_STATUSES, final=("retired",),
    final_suffix="; status is final", action="paint_booth_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def _verdict(booth: dict[str, Any], velocity_milli: int, pressure_pa: int) -> str:
    design = int(booth["design_velocity_milli"])
    limit = int(booth["max_pressure_pa"])
    if velocity_milli * 100 >= design * 90 and pressure_pa <= limit:
        return "pass"
    if velocity_milli * 100 >= design * 75 and pressure_pa * 100 <= limit * 120:
        return "watch"
    return "fail"


def record_reading(
    store: Store,
    actor: str | None,
    code: str,
    booth_code: str,
    velocity_milli: int,
    pressure_pa: int,
    read_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one face-velocity and pressure reading."""
    if velocity_milli < 0 or pressure_pa < 0:
        raise ValidationError("velocity and pressure must not be negative")
    booth = get_booth(store, booth_code)
    verdict = _verdict(booth, velocity_milli, pressure_pa)
    store.insert_audited(
        actor,
        "booth_reading",
        clean_code(code, "reading code"),
        f"booth={booth['code']} verdict={verdict}",
        "booth_readings",
        {
            "code": clean_code(code, "reading code"),
            "booth_id": booth["id"],
            "velocity_milli": velocity_milli,
            "pressure_pa": pressure_pa,
            "verdict": verdict,
            "read_on": date_or_today(read_on, "reading date"),
            "notes": notes.strip(),
        },
        "booth reading",
    )
    return get_booth(store, str(booth["code"]))


def change_filter(
    store: Store,
    actor: str | None,
    code: str,
    booth_code: str,
    filter_kind: str = "",
    cost_cents: int = 0,
    changed_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record a filter change with its cost."""
    if cost_cents < 0:
        raise ValidationError("filter cost must not be negative")
    booth = get_booth(store, booth_code)
    store.insert_audited(
        actor,
        "booth_filter_change",
        clean_code(code, "change code"),
        f"booth={booth['code']} cost_cents={cost_cents}",
        "booth_filter_changes",
        {
            "code": clean_code(code, "change code"),
            "booth_id": booth["id"],
            "filter_kind": filter_kind.strip(),
            "cost_cents": cost_cents,
            "changed_on": date_or_today(changed_on, "changed date"),
            "notes": notes.strip(),
        },
        "filter change",
    )
    return get_booth(store, str(booth["code"]))


def report(store: Store) -> dict[str, Any]:
    """Failing and watch booths, unmeasured booths, filter cost."""
    booths = list_booths(store)
    return {
        "booths": len(booths),
        "failing": [b["code"] for b in booths if b["latest_verdict"] == "fail"],
        "watch": [b["code"] for b in booths if b["latest_verdict"] == "watch"],
        "never_measured": [b["code"] for b in booths if b["latest_on"] is None],
        "filter_cost_cents": sum(int(b["filter_cost_cents"]) for b in booths),
        "by_booth": [
            {
                "code": b["code"],
                "status": b["status"],
                "latest_verdict": b["latest_verdict"],
                "filter_changes": b["filter_changes_count"],
                "filter_cost_cents": b["filter_cost_cents"],
            }
            for b in booths
        ],
    }
