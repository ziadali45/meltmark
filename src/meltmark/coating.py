"""Coating lines: paint and powder coating of finished castings.

Each line records its dry-film window and, where cure applies,
its cure-oven window. A run is judged against those recorded
windows; material use is priced per coated unit so coating cost
is visible per part."""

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


def record_run(
    store: Store,
    actor: str | None,
    code: str,
    line_code: str,
    part_number: str,
    quantity: int,
    film_micron: int,
    cure_temp_c: int = 0,
    run_on: str | None = None,
) -> dict[str, Any]:
    """Record one coating run; film and cure are judged against
    the line's recorded windows."""
    cleaned = clean_code(code, "coating run code")
    require_positive(quantity, "quantity")
    require_positive(film_micron, "film micron")
    if cure_temp_c < 0:
        raise ValidationError("cure temperature must not be negative")
    day = date_or_today(run_on, "run on")
    with store.audited(actor, "coating_run", "coating_line", line_code) as entry:
        row = line(store, line_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"coating line {row['code']} is retired; runs closed")
        verdict, flags = judge_run(row, film_micron, cure_temp_c)
        entry.detail = f"run={cleaned} quantity={quantity} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "coating_runs",
            {
                "code": cleaned,
                "line_id": row["id"],
                "part_number": clean_text(part_number, "part number"),
                "quantity": quantity,
                "run_on": day,
                "film_micron": film_micron,
                "cure_temp_c": cure_temp_c,
                "verdict": verdict,
            },
            "coating run",
            cleaned,
        )
    result = line(store, line_code)
    result["recorded_run"] = {"code": cleaned, "verdict": verdict, "flags": flags}
    return result


def record_material(
    store: Store,
    actor: str | None,
    code: str,
    line_code: str,
    kg: int,
    used_on: str | None = None,
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Record coating material used on one line."""
    cleaned = clean_code(code, "coating material code")
    require_positive(kg, "material kg")
    if cost_cents < 0:
        raise ValidationError("material cost must not be negative")
    day = date_or_today(used_on, "used on")
    with store.audited(actor, "coating_material", "coating_line", line_code) as entry:
        row = line(store, line_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"coating line {row['code']} is retired; material closed")
        entry.detail = f"material={cleaned} kg={kg} cost_cents={cost_cents}"
        store.insert_audited_row(
            entry,
            "coating_materials",
            {
                "code": cleaned,
                "line_id": row["id"],
                "used_on": day,
                "kg": kg,
                "cost_cents": cost_cents,
                "notes": notes.strip(),
            },
            "coating material",
            cleaned,
        )
    return line(store, line_code)


def set_line_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a coating line between running, standby, maintenance
    and retired. A retired line is terminal."""
    chosen = specs.check_member(status, specs.COATING_LINE_STATUSES, "status")
    with store.audited(actor, "coating_line_status", "coating_line", code) as entry:
        row = line(store, code)
        entry.code = row["code"]
        if row["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"coating line {row['code']} is retired; status is final")
        entry.detail = f"status {row['status']} -> {chosen}"
        store.conn.execute("UPDATE coating_lines SET status = ? WHERE id = ?", (chosen, row["id"]))
    return line(store, code)


def coating_report(store: Store) -> dict[str, Any]:
    """Coated quantity, action runs and material cost per unit
    by line."""
    rows = lines(store)
    return {
        "lines": len(rows),
        "coated_quantity": sum(int(row["coated_quantity"]) for row in rows),
        "action_runs": sum(int(row["action_runs"]) for row in rows),
        "material_kg": sum(int(row["material_kg"]) for row in rows),
        "material_cost_cents": sum(int(row["material_cost_cents"]) for row in rows),
        "per_line": [
            {
                "code": row["code"],
                "kind": row["kind"],
                "coated_quantity": row["coated_quantity"],
                "action_runs": row["action_runs"],
                "material_cents_per_unit_milli": row["material_cents_per_unit_milli"],
            }
            for row in rows
        ],
    }
