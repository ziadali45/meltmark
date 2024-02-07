"""Moulding line balancing: stations with cycle times and crew,
judged against takt for a demanded number of molds per shift.

Available time is shift minutes less planned downtime. Takt is
available seconds per demanded mold. A station's effective cycle is
its cycle seconds divided by parallel units; loaded past takt it is
the bottleneck and demand cannot be met. Balance efficiency is total
station work over stations-times-bottleneck cycle.
"""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, require_positive


def create_line(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    shift_minutes: int = 450,
    planned_downtime_minutes: int = 30,
) -> dict[str, Any]:
    """Create a moulding line. Downtime must leave working time."""
    code = clean_code(code, "line code")
    name = clean_text(name, "line name")
    require_positive(shift_minutes, "shift minutes")
    if planned_downtime_minutes < 0 or planned_downtime_minutes >= shift_minutes:
        raise ValidationError(
            f"planned downtime {planned_downtime_minutes} must be under "
            f"the {shift_minutes} minute shift"
        )
    with store.audited(actor, "create", "moulding_line", code) as entry:
        entry.detail = f"shift={shift_minutes}m downtime={planned_downtime_minutes}m"
        store.insert_unique(
            "INSERT INTO moulding_lines (code, name, shift_minutes, "
            "planned_downtime_minutes, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (code, name, shift_minutes, planned_downtime_minutes, entry.actor, utc_now()),
            "moulding line",
            code,
        )
    return get_line(store, code)


def get_line(store: Store, code: str) -> dict[str, Any]:
    """One line with stations in sequence order."""
    row = store.by_code("SELECT * FROM moulding_lines WHERE code = ?", code, "moulding line")
    row["stations"] = store.rows(
        "SELECT * FROM line_stations WHERE line_id = ? ORDER BY sequence", (row["id"],)
    )
    row["available_minutes"] = int(row["shift_minutes"]) - int(row["planned_downtime_minutes"])
    return row


def list_lines(store: Store, status: str | None = None) -> Rows:
    """Lines with station and operator counts in one grouped query."""
    wanted = specs.check_member(status, specs.LINE_STATUSES, "status") if status else None
    return store.filtered(
        "SELECT l.*, COUNT(s.id) AS station_count, "
        "COALESCE(SUM(s.operators), 0) AS operators "
        "FROM moulding_lines l LEFT JOIN line_stations s ON s.line_id = l.id",
        [("l.status = ?", wanted)],
        "l.code",
        group_by="l.id",
    )


set_line_status = transitions.status_setter(
    "moulding_line", "moulding_lines", "moulding line", get_line,
    specs.LINE_STATUSES, final=("retired",),
)  # fmt: skip


def add_station(
    store: Store,
    actor: str | None,
    code: str,
    line_code: str,
    sequence: int,
    station_kind: str,
    cycle_seconds: int,
    operators: int = 1,
    parallel_units: int = 1,
) -> dict[str, Any]:
    """Add a station at a sequence position. One station per position,
    so the flow order is never ambiguous."""
    code = clean_code(code, "station code")
    kind = specs.check_member(station_kind, specs.STATION_KINDS, "station kind")
    require_positive(sequence, "sequence")
    require_positive(cycle_seconds, "cycle seconds")
    require_positive(operators, "operators")
    require_positive(parallel_units, "parallel units")
    with store.audited(actor, "add_station", "moulding_line", line_code) as entry:
        line = get_line(store, line_code)
        entry.code = line["code"]
        entry.detail = f"station={code} seq={sequence} cycle={cycle_seconds}s"
        if line["status"] == "retired":
            raise ConflictError(f"line {line['code']} is retired; stations are frozen")
        if any(int(s["sequence"]) == sequence for s in line["stations"]):
            raise ConflictError(f"line {line['code']} already has a station at {sequence}")
        store.insert_unique(
            "INSERT INTO line_stations (code, line_id, sequence, station_kind, "
            "cycle_seconds, operators, parallel_units, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                line["id"],
                sequence,
                kind,
                cycle_seconds,
                operators,
                parallel_units,
                entry.actor,
                utc_now(),
            ),
            "line station",
            code,
        )
    return get_line(store, line_code)
