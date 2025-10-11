"""Die casting: high-pressure cells and the dies they run.

A die carries its cavity count and a service interval in
shots; every run adds its shots to the die counter, so a die
past its interval is visible before it starts making scrap.
Run yield and castings per shot come from the run rows."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text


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
