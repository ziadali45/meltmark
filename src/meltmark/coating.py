"""Coating lines: paint and powder coating of finished castings.

Each line records its dry-film window and, where cure applies,
its cure-oven window. A run is judged against those recorded
windows; material use is priced per coated unit so coating cost
is visible per part."""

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
        coated = line_runs.summarise_runs(row, "coated_quantity")
        entities.summarise_children(
            row,
            "materials",
            sum_fields={"material_kg": "kg", "material_cost_cents": "cost_cents"},
        )
        row["material_cents_per_unit_milli"] = line_runs.per_unit_milli(
            int(row["material_cost_cents"]), coated
        )
    return rows


line = entities.code_getter("coating_lines", "coating line", _with_runs, "line code")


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
    verdict, flags = judge_run(line(store, line_code), film_micron, cure_temp_c)
    return line_runs.record_judged_run(
        store,
        actor,
        run_entity="coating_run",
        line_entity="coating_line",
        line_what="coating line",
        get_line=line,
        line_code=line_code,
        run_code=cleaned,
        part_number=part_number,
        quantity=quantity,
        run_on=date_or_today(run_on, "run on"),
        verdict=verdict,
        flags=flags,
        measured={"film_micron": film_micron, "cure_temp_c": cure_temp_c},
        table="coating_runs",
        what="coating run",
    )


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
    return line_runs.record_line_child(
        store,
        actor,
        child_entity="coating_material",
        line_entity="coating_line",
        line_what="coating line",
        closed_what="material",
        get_line=line,
        line_code=line_code,
        child_code=cleaned,
        detail=f"material={cleaned} kg={kg} cost_cents={cost_cents}",
        fields={
            "used_on": date_or_today(used_on, "used on"),
            "kg": kg,
            "cost_cents": cost_cents,
            "notes": notes.strip(),
        },
        table="coating_materials",
        what="coating material",
    )


# Running, standby, maintenance, retired; retired is terminal.
set_line_status = transitions.status_setter(
    "coating_line", "coating_lines", "coating line", line,
    specs.COATING_LINE_STATUSES, final=("retired",),
    final_suffix="; status is final", action="coating_line_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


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
