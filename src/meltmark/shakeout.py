"""Shakeout lines: separating castings from moulding sand.

Each line records its shakeout temperature ceiling and minimum
cooling time. A run hotter than the ceiling, or shaken out
before the cooling minimum, is flagged for distortion and sand
burn-on risk; returned sand is tracked per line."""

from typing import Any

from meltmark import entities, line_runs, specs, units
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store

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


def _prepare_line(values: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Validate a shakeout line's temperature ceiling and
    cooling minimum into the audit detail and fields."""
    units.require_positive(values["temp_max_c"], "shakeout temperature ceiling C")
    if values["cooling_min_minutes"] < 0:
        raise ValidationError("cooling minimum must not be negative")
    detail = (
        f"temp_max_c={values['temp_max_c']} cooling_min_minutes={values['cooling_min_minutes']}"
    )
    return detail, values


register_line = _KIND.registrar(
    (("temp_max_c", line_runs.REQUIRED), ("cooling_min_minutes", 0)),
    _prepare_line,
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


def _validate_run(measured: dict[str, Any]) -> None:
    units.require_positive(measured["temp_c"], "shakeout temperature C")
    if measured["cooling_minutes"] < 0:
        raise ValidationError("cooling minutes must not be negative")


record_run = _KIND.run_recorder(
    (("temp_c", line_runs.REQUIRED), ("cooling_minutes", 0)),
    _validate_run,
    lambda row, m: judge_run(row, m["temp_c"], m["cooling_minutes"]),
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
    cleaned = units.clean_code(code, "sand return code")
    units.require_positive(kg, "returned sand kg")
    return _KIND.record_child(
        store,
        actor,
        child_entity="sand_return",
        closed_what="returns",
        line_code=line_code,
        child_code=cleaned,
        detail=f"return={cleaned} kg={kg}",
        fields={
            "returned_on": units.date_or_today(returned_on, "returned on"),
            "kg": kg,
            "notes": notes.strip(),
        },
        table="sand_returns",
        what="sand return",
    )


set_line_status = _KIND.status_setter(specs.SHAKEOUT_LINE_STATUSES)


def shakeout_report(store: Store) -> dict[str, Any]:
    """Shaken quantity, action runs and returned sand by line."""
    return line_runs.line_report(
        lines(store),
        "shaken_quantity",
        ("sand_returned_kg",),
        ("code", "shaken_quantity", "action_runs", "sand_kg_per_unit_milli"),
    )
