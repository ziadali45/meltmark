"""Coating lines: paint and powder coating of finished castings.

Each line records its dry-film window and, where cure applies,
its cure-oven window. A run is judged against those recorded
windows; material use is priced per coated unit so coating cost
is visible per part."""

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
    kind: str,
    film_min_micron: int,
    film_max_micron: int,
    cure_min_c: int = 0,
    cure_max_c: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one coating line with its film and cure windows."""
    cleaned = clean_code(code, "coating line code")
    chosen = specs.check_member(kind, specs.COATING_KINDS, "kind")
    require_positive(film_min_micron, "film minimum micron")
    if film_max_micron < film_min_micron:
        raise ValidationError("film window is inverted")
    if cure_max_c and cure_max_c < cure_min_c:
        raise ValidationError("cure window is inverted")
    store.insert_audited(
        actor,
        "coating_line",
        cleaned,
        f"kind={chosen} film={film_min_micron}-{film_max_micron}um",
        "coating_lines",
        {
            "code": cleaned,
            "name": clean_text(name, "line name"),
            "kind": chosen,
            "status": "standby",
            "film_min_micron": film_min_micron,
            "film_max_micron": film_max_micron,
            "cure_min_c": cure_min_c,
            "cure_max_c": cure_max_c,
            "notes": notes.strip(),
        },
        "coating line",
    )
    return line(store, cleaned)


def _with_runs(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "coating_runs", "line_id", "runs", "run_on, code")
    store.attach_children(rows, "coating_materials", "line_id", "materials", "used_on, code")
    for row in rows:
        runs = row["runs"]
        row["run_count"] = len(runs)
        row["coated_quantity"] = sum(int(r["quantity"]) for r in runs)
        row["action_runs"] = sum(1 for r in runs if r["verdict"] == "action_required")
        row["material_kg"] = sum(int(m["kg"]) for m in row["materials"])
        row["material_cost_cents"] = sum(int(m["cost_cents"]) for m in row["materials"])
        row["material_cents_per_unit_milli"] = (
            row["material_cost_cents"] * 1000 // row["coated_quantity"]
            if row["coated_quantity"]
            else None
        )
    return rows


def line(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM coating_lines WHERE code = ?", code, "coating line", "line code"
    )
    return _with_runs(store, [row])[0]


def lines(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM coating_lines",
        [
            specs.member_filter("kind = ?", kind, specs.COATING_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.COATING_LINE_STATUSES, "status"),
        ],
        "code",
    )
    return _with_runs(store, rows)


def judge_run(row: dict[str, Any], film_micron: int, cure_temp_c: int) -> tuple[str, list[str]]:
    """Verdict for one coating run against recorded windows."""
    flags: list[str] = []
    if film_micron < int(row["film_min_micron"]) or film_micron > int(row["film_max_micron"]):
        flags.append("film_thickness")
    if (
        int(row["cure_max_c"])
        and cure_temp_c
        and (cure_temp_c < int(row["cure_min_c"]) or cure_temp_c > int(row["cure_max_c"]))
    ):
        flags.append("cure_temperature")
    if flags:
        return "action_required", flags
    edge = max(1, int(row["film_max_micron"]) // 10)
    if film_micron <= int(row["film_min_micron"]) + edge:
        return "watch", ["film_watch"]
    if film_micron >= int(row["film_max_micron"]) - edge:
        return "watch", ["film_watch"]
    return "within", flags
