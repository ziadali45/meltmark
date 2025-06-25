"""Shakeout lines: separating castings from moulding sand.

Each line records its shakeout temperature ceiling and minimum
cooling time. A run hotter than the ceiling, or shaken out
before the cooling minimum, is flagged for distortion and sand
burn-on risk; returned sand is tracked per line."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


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


def record_run(
    store: Store,
    actor: str | None,
    code: str,
    line_code: str,
    part_number: str,
    quantity: int,
    temp_c: int,
    cooling_minutes: int = 0,
    run_on: str | None = None,
) -> dict[str, Any]:
    """Record one shakeout run; temperature and cooling are
    judged against the line's recorded limits."""
    cleaned = clean_code(code, "shakeout run code")
    require_positive(quantity, "quantity")
    require_positive(temp_c, "shakeout temperature C")
    if cooling_minutes < 0:
        raise ValidationError("cooling minutes must not be negative")
    day = date_or_today(run_on, "run on")
    with store.audited(actor, "shakeout_run", "shakeout_line", line_code) as entry:
        row = line(store, line_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"shakeout line {row['code']} is retired; runs closed")
        verdict, flags = judge_run(row, temp_c, cooling_minutes)
        entry.detail = f"run={cleaned} quantity={quantity} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "shakeout_runs",
            {
                "code": cleaned,
                "line_id": row["id"],
                "part_number": clean_text(part_number, "part number"),
                "quantity": quantity,
                "run_on": day,
                "temp_c": temp_c,
                "cooling_minutes": cooling_minutes,
                "verdict": verdict,
            },
            "shakeout run",
            cleaned,
        )
    result = line(store, line_code)
    result["recorded_run"] = {"code": cleaned, "verdict": verdict, "flags": flags}
    return result


def record_sand_return(
    store: Store,
    actor: str | None,
    code: str,
    line_code: str,
    kg: int,
    returned_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record moulding sand returned from one shakeout line."""
    cleaned = clean_code(code, "sand return code")
    require_positive(kg, "returned sand kg")
    day = date_or_today(returned_on, "returned on")
    with store.audited(actor, "sand_return", "shakeout_line", line_code) as entry:
        row = line(store, line_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"shakeout line {row['code']} is retired; returns closed")
        entry.detail = f"return={cleaned} kg={kg}"
        store.insert_audited_row(
            entry,
            "sand_returns",
            {
                "code": cleaned,
                "line_id": row["id"],
                "returned_on": day,
                "kg": kg,
                "notes": notes.strip(),
            },
            "sand return",
            cleaned,
        )
    return line(store, line_code)


def set_line_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a shakeout line between running, standby, maintenance
    and retired. A retired line is terminal."""
    chosen = specs.check_member(status, specs.SHAKEOUT_LINE_STATUSES, "status")
    with store.audited(actor, "shakeout_line_status", "shakeout_line", code) as entry:
        row = line(store, code)
        entry.code = row["code"]
        if row["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"shakeout line {row['code']} is retired; status is final")
        entry.detail = f"status {row['status']} -> {chosen}"
        store.conn.execute("UPDATE shakeout_lines SET status = ? WHERE id = ?", (chosen, row["id"]))
    return line(store, code)


def shakeout_report(store: Store) -> dict[str, Any]:
    """Shaken quantity, action runs and returned sand by line."""
    rows = lines(store)
    return {
        "lines": len(rows),
        "shaken_quantity": sum(int(row["shaken_quantity"]) for row in rows),
        "action_runs": sum(int(row["action_runs"]) for row in rows),
        "sand_returned_kg": sum(int(row["sand_returned_kg"]) for row in rows),
        "per_line": [
            {
                "code": row["code"],
                "shaken_quantity": row["shaken_quantity"],
                "action_runs": row["action_runs"],
                "sand_kg_per_unit_milli": row["sand_kg_per_unit_milli"],
            }
            for row in rows
        ],
    }
