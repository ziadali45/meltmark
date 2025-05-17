"""Fettling cells: grinding and trimming castings after
shakeout.

Each cell records its wheel-diameter floor and extraction
velocity floor. A check below either floor fails the cell, and
a failed latest check blocks running status until a later pass
is recorded."""

from typing import Any

from meltmark import specs
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive


def register_cell(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    wheel_kind: str,
    wheel_diameter_min_mm: int,
    extraction_min_milli_ms: int = 500,
    notes: str = "",
) -> dict[str, Any]:
    """Register one fettling cell with wheel and extraction
    floors."""
    cleaned = clean_code(code, "fettling cell code")
    chosen = specs.check_member(wheel_kind, specs.WHEEL_KINDS, "wheel kind")
    require_positive(wheel_diameter_min_mm, "wheel diameter floor mm")
    require_positive(extraction_min_milli_ms, "extraction floor milli m/s")
    store.insert_audited(
        actor,
        "fettling_cell",
        cleaned,
        f"wheel={chosen} diameter_min_mm={wheel_diameter_min_mm}",
        "fettling_cells",
        {
            "code": cleaned,
            "name": clean_text(name, "cell name"),
            "status": "standby",
            "wheel_kind": chosen,
            "wheel_diameter_min_mm": wheel_diameter_min_mm,
            "extraction_min_milli_ms": extraction_min_milli_ms,
            "notes": notes.strip(),
        },
        "fettling cell",
    )
    return cell(store, cleaned)


def _with_checks(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "wheel_checks", "cell_id", "checks", "checked_on, code")
    store.attach_children(rows, "fettling_shifts", "cell_id", "shifts", "worked_on, code")
    for row in rows:
        checks = row["checks"]
        latest = checks[-1] if checks else None
        row["check_count"] = len(checks)
        row["latest_result"] = latest["result"] if latest else None
        row["latest_wheel_diameter_mm"] = latest["wheel_diameter_mm"] if latest else None
        row["fettled_quantity"] = sum(int(s["quantity"]) for s in row["shifts"])
        row["fettling_minutes"] = sum(int(s["minutes"]) for s in row["shifts"])
        row["minutes_per_unit_milli"] = (
            row["fettling_minutes"] * 1000 // row["fettled_quantity"]
            if row["fettled_quantity"]
            else None
        )
    return rows


def cell(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM fettling_cells WHERE code = ?", code, "fettling cell", "cell code"
    )
    return _with_checks(store, [row])[0]


def cells(store: Store, wheel_kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM fettling_cells",
        [
            specs.member_filter("wheel_kind = ?", wheel_kind, specs.WHEEL_KINDS, "wheel kind"),
            specs.member_filter("status = ?", status, specs.FETTLING_CELL_STATUSES, "status"),
        ],
        "code",
    )
    return _with_checks(store, rows)


def judge_check(
    row: dict[str, Any], wheel_diameter_mm: int, extraction_milli_ms: int
) -> tuple[str, list[str]]:
    """Result for one wheel and extraction check."""
    flags: list[str] = []
    if wheel_diameter_mm < int(row["wheel_diameter_min_mm"]):
        flags.append("wheel_diameter")
    if extraction_milli_ms and extraction_milli_ms < int(row["extraction_min_milli_ms"]):
        flags.append("extraction")
    if flags:
        return "fail", flags
    if wheel_diameter_mm < int(row["wheel_diameter_min_mm"]) * 11 // 10:
        return "watch", ["wheel_watch"]
    if extraction_milli_ms and extraction_milli_ms < int(row["extraction_min_milli_ms"]) * 6 // 5:
        return "watch", ["extraction_watch"]
    return "pass", flags
