"""Shakeout lines: separating castings from moulding sand.

Each line records its shakeout temperature ceiling and minimum
cooling time. A run hotter than the ceiling, or shaken out
before the cooling minimum, is flagged for distortion and sand
burn-on risk; returned sand is tracked per line."""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive


def register_line(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    temp_max_c: int,
    cooling_min_minutes: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one shakeout line with temperature and cooling
    limits."""
    cleaned = clean_code(code, "shakeout line code")
    require_positive(temp_max_c, "shakeout temperature ceiling C")
    if cooling_min_minutes < 0:
        raise ValidationError("cooling minimum must not be negative")
    store.insert_audited(
        actor,
        "shakeout_line",
        cleaned,
        f"temp_max_c={temp_max_c} cooling_min_minutes={cooling_min_minutes}",
        "shakeout_lines",
        {
            "code": cleaned,
            "name": clean_text(name, "line name"),
            "status": "standby",
            "temp_max_c": temp_max_c,
            "cooling_min_minutes": cooling_min_minutes,
            "notes": notes.strip(),
        },
        "shakeout line",
    )
    return line(store, cleaned)


def _with_runs(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "shakeout_runs", "line_id", "runs", "run_on, code")
    store.attach_children(rows, "sand_returns", "line_id", "returns", "returned_on, code")
    for row in rows:
        runs = row["runs"]
        row["run_count"] = len(runs)
        row["shaken_quantity"] = sum(int(r["quantity"]) for r in runs)
        row["action_runs"] = sum(1 for r in runs if r["verdict"] == "action_required")
        row["sand_returned_kg"] = sum(int(r["kg"]) for r in row["returns"])
        row["sand_kg_per_unit_milli"] = (
            row["sand_returned_kg"] * 1000 // row["shaken_quantity"]
            if row["shaken_quantity"]
            else None
        )
    return rows


def line(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM shakeout_lines WHERE code = ?", code, "shakeout line", "line code"
    )
    return _with_runs(store, [row])[0]


def lines(store: Store, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM shakeout_lines",
        [specs.member_filter("status = ?", status, specs.SHAKEOUT_LINE_STATUSES, "status")],
        "code",
    )
    return _with_runs(store, rows)


def judge_run(row: dict[str, Any], temp_c: int, cooling_minutes: int) -> tuple[str, list[str]]:
    """Verdict for one shakeout run against recorded limits."""
    flags: list[str] = []
    if temp_c > int(row["temp_max_c"]):
        flags.append("shakeout_temperature")
    if (
        int(row["cooling_min_minutes"])
        and cooling_minutes
        and (cooling_minutes < int(row["cooling_min_minutes"]))
    ):
        flags.append("cooling_time")
    if flags:
        return "action_required", flags
    if temp_c > int(row["temp_max_c"]) - 25:
        return "watch", ["temperature_watch"]
    return "within", flags
