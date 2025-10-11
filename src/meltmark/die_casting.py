"""Die casting: high-pressure cells and the dies they run.

A die carries its cavity count and a service interval in
shots; every run adds its shots to the die counter, so a die
past its interval is visible before it starts making scrap.
Run yield and castings per shot come from the run rows."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today


def create_cell(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    clamp_tonnes: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one die-casting cell by clamp force."""
    cleaned = clean_code(code, "cell code")
    if clamp_tonnes < 0:
        raise ValidationError("clamp tonnes must not be negative")
    store.insert_audited(
        actor,
        "die_cell",
        cleaned,
        f"name={name.strip()} clamp_tonnes={clamp_tonnes}",
        "die_cells",
        {
            "code": cleaned,
            "name": clean_text(name, "cell name"),
            "clamp_tonnes": clamp_tonnes,
            "status": "available",
            "notes": notes.strip(),
        },
        "die cell",
    )
    return get_cell(store, cleaned)


def _decorate_cells(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "die_casting_runs", "cell_id", "runs", "run_on, code")
    for row in rows:
        runs = row["runs"]
        good = sum(int(r["good_castings"]) for r in runs)
        scrap = sum(int(r["scrap_castings"]) for r in runs)
        row["runs_count"] = len(runs)
        row["shots"] = sum(int(r["shots"]) for r in runs)
        row["good_castings"] = good
        row["scrap_castings"] = scrap
        row["yield_bp"] = good * 10000 // (good + scrap) if good + scrap else None
    return rows


def get_cell(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM die_cells WHERE code = ?", code, "die cell", "cell code")
    return _decorate_cells(store, [row])[0]


def list_cells(store: Store, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM die_cells",
        [specs.member_filter("status = ?", status, specs.DIE_CELL_STATUSES, "status")],
        "clamp_tonnes, name, code",
    )
    return _decorate_cells(store, rows)


# Available, running, maintenance, retired; retired is terminal.
set_cell_status = transitions.status_setter(
    "die_cell", "die_cells", "die cell", get_cell,
    specs.DIE_CELL_STATUSES, final=("retired",),
    final_suffix="; status is final", action="die_cell_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def create_die(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str = "",
    cavities: int = 1,
    service_interval_shots: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one casting die with its service interval."""
    cleaned = clean_code(code, "die code")
    if cavities <= 0 or service_interval_shots < 0:
        raise ValidationError("cavities must be positive and interval not negative")
    store.insert_audited(
        actor,
        "casting_die",
        cleaned,
        f"part={part_number.strip()} cavities={cavities}",
        "casting_dies",
        {
            "code": cleaned,
            "part_number": part_number.strip(),
            "cavities": cavities,
            "service_interval_shots": service_interval_shots,
            "shots_since_service": 0,
            "status": "available",
            "notes": notes.strip(),
        },
        "casting die",
    )
    return get_die(store, cleaned)


def _decorate_dies(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "die_casting_runs", "die_id", "runs", "run_on, code")
    for row in rows:
        interval = int(row["service_interval_shots"])
        since = int(row["shots_since_service"])
        row["runs_count"] = len(row["runs"])
        row["service_due"] = bool(interval and since >= interval)
        row["shots_to_service"] = interval - since if interval else None
    return rows


def get_die(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM casting_dies WHERE code = ?", code, "casting die", "die code"
    )
    return _decorate_dies(store, [row])[0]


def list_dies(store: Store, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM casting_dies",
        [specs.member_filter("status = ?", status, specs.DIE_STATUSES, "status")],
        "part_number, code",
    )
    return _decorate_dies(store, rows)


# Available, mounted, service, retired; retired is terminal.
set_die_status = transitions.status_setter(
    "casting_die", "casting_dies", "casting die", get_die,
    specs.DIE_STATUSES, final=("retired",),
    final_suffix="; status is final", action="casting_die_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def record_run(
    store: Store,
    actor: str | None,
    code: str,
    cell_code: str,
    die_code: str,
    shots: int,
    good_castings: int,
    alloy_code: str = "",
    scrap_castings: int = 0,
    cycle_seconds: int = 0,
    die_temp_c: int = 0,
    run_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one production run; shots advance the die counter."""
    cleaned = clean_code(code, "run code")
    if shots <= 0 or good_castings < 0 or scrap_castings < 0:
        raise ValidationError("shots must be positive and castings not negative")
    cell = get_cell(store, cell_code)
    if cell["status"] in ("maintenance", "retired"):
        raise ConflictError(f"cell {cell['code']} is {cell['status']}; cannot run")
    die = get_die(store, die_code)
    if die["status"] in ("service", "retired"):
        raise ConflictError(f"die {die['code']} is {die['status']}; cannot run")
    store.insert_audited(
        actor,
        "die_casting_run",
        cleaned,
        f"cell={cell['code']} die={die['code']} shots={shots}",
        "die_casting_runs",
        {
            "code": cleaned,
            "cell_id": cell["id"],
            "die_id": die["id"],
            "alloy_code": alloy_code.strip(),
            "shots": shots,
            "good_castings": good_castings,
            "scrap_castings": scrap_castings,
            "cycle_seconds": cycle_seconds,
            "die_temp_c": die_temp_c,
            "run_on": date_or_today(run_on, "run date"),
            "notes": notes.strip(),
        },
        "die casting run",
    )
    with store.audited(actor, "casting_die_shots", "casting_die", str(die["code"])) as entry:
        entry.detail = f"shots+={shots}"
        store.conn.execute(
            "UPDATE casting_dies SET shots_since_service = shots_since_service + ? WHERE id = ?",
            (shots, die["id"]),
        )
    return get_cell(store, str(cell["code"]))


def service_die(store: Store, actor: str | None, die_code: str) -> dict[str, Any]:
    """Reset the shot counter after die service."""
    die = get_die(store, die_code)
    with store.audited(actor, "casting_die_service", "casting_die", str(die["code"])) as entry:
        entry.detail = f"shots_since_service={die['shots_since_service']}->0"
        store.conn.execute(
            "UPDATE casting_dies SET shots_since_service = 0, status = 'available' WHERE id = ?",
            (die["id"],),
        )
    return get_die(store, str(die["code"]))


def report(store: Store) -> dict[str, Any]:
    """Cell yield and dies due for service."""
    cells = list_cells(store)
    dies = list_dies(store)
    return {
        "cells": len(cells),
        "dies": len(dies),
        "shots": sum(int(c["shots"]) for c in cells),
        "good_castings": sum(int(c["good_castings"]) for c in cells),
        "scrap_castings": sum(int(c["scrap_castings"]) for c in cells),
        "service_due": [
            {
                "code": d["code"],
                "part_number": d["part_number"],
                "shots_since_service": d["shots_since_service"],
                "service_interval_shots": d["service_interval_shots"],
            }
            for d in dies
            if d["service_due"]
        ],
        "low_yield": [
            {"code": c["code"], "yield_bp": c["yield_bp"]}
            for c in cells
            if c["yield_bp"] is not None and int(c["yield_bp"]) < 9000
        ],
        "by_cell": [
            {
                "code": c["code"],
                "clamp_tonnes": c["clamp_tonnes"],
                "shots": c["shots"],
                "yield_bp": c["yield_bp"],
            }
            for c in cells
        ],
    }
