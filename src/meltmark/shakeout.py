"""Shakeout lines: separating castings from moulding sand.

Each line records its shakeout temperature ceiling and minimum
cooling time. A run hotter than the ceiling, or shaken out
before the cooling minimum, is flagged for distortion and sand
burn-on risk; returned sand is tracked per line."""

from typing import Any

from meltmark import entities, line_runs, specs, transitions
from meltmark.errors import ValidationError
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


_with_runs = line_runs.line_decorator(
    "shakeout_runs",
    "sand_returns",
    "returns",
    "returned_on, code",
    "shaken_quantity",
    {"sand_returned_kg": "kg"},
    "sand_kg_per_unit_milli",
    "sand_returned_kg",
)


line = entities.code_getter("shakeout_lines", "shakeout line", _with_runs, "line code")

_KIND = line_runs.LineKind(
    line_entity="shakeout_line",
    line_what="shakeout line",
    run_entity="shakeout_run",
    run_table="shakeout_runs",
    run_what="shakeout run",
    get_line=line,
)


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
    verdict, flags = judge_run(line(store, line_code), temp_c, cooling_minutes)
    return _KIND.record_run(
        store,
        actor,
        line_code,
        cleaned,
        part_number,
        quantity,
        date_or_today(run_on, "run on"),
        verdict,
        flags,
        {"temp_c": temp_c, "cooling_minutes": cooling_minutes},
    )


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
    return _KIND.record_child(
        store,
        actor,
        child_entity="sand_return",
        closed_what="returns",
        line_code=line_code,
        child_code=cleaned,
        detail=f"return={cleaned} kg={kg}",
        fields={
            "returned_on": date_or_today(returned_on, "returned on"),
            "kg": kg,
            "notes": notes.strip(),
        },
        table="sand_returns",
        what="sand return",
    )


# Running, standby, maintenance, retired; retired is terminal.
set_line_status = transitions.status_setter(
    "shakeout_line", "shakeout_lines", "shakeout line", line,
    specs.SHAKEOUT_LINE_STATUSES, final=("retired",),
    final_suffix="; status is final", action="shakeout_line_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def shakeout_report(store: Store) -> dict[str, Any]:
    """Shaken quantity, action runs and returned sand by line."""
    return line_runs.line_report(
        lines(store),
        "shaken_quantity",
        ("sand_returned_kg",),
        ("code", "shaken_quantity", "action_runs", "sand_kg_per_unit_milli"),
    )
