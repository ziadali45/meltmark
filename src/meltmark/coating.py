"""Coating lines: paint and powder coating of finished castings.

Each line records its dry-film window and, where cure applies,
its cure-oven window. A run is judged against those recorded
windows; material use is priced per coated unit so coating cost
is visible per part."""

from typing import Any

from meltmark import entities, line_runs, specs, units
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store

_with_runs = line_runs.line_decorator(
    "coating_runs",
    "coating_materials",
    "materials",
    "used_on, code",
    "coated_quantity",
    {"material_kg": "kg", "material_cost_cents": "cost_cents"},
    "material_cents_per_unit_milli",
    "material_cost_cents",
)


line = entities.code_getter("coating_lines", "coating line", _with_runs, "line code")

_KIND = line_runs.LineKind(
    line_entity="coating_line",
    line_what="coating line",
    run_entity="coating_run",
    run_table="coating_runs",
    run_what="coating run",
    get_line=line,
)


def _prepare_line(values: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Validate a coating line's film and cure windows into
    the audit detail and recorded fields."""
    chosen = specs.check_member(values["kind"], specs.COATING_KINDS, "kind")
    units.require_positive(values["film_min_micron"], "film minimum micron")
    if values["film_max_micron"] < values["film_min_micron"]:
        raise ValidationError("film window is inverted")
    if values["cure_max_c"] and values["cure_max_c"] < values["cure_min_c"]:
        raise ValidationError("cure window is inverted")
    detail = f"kind={chosen} film={values['film_min_micron']}-{values['film_max_micron']}um"
    return detail, {**values, "kind": chosen}


register_line = _KIND.registrar(
    (
        ("kind", line_runs.REQUIRED),
        ("film_min_micron", line_runs.REQUIRED),
        ("film_max_micron", line_runs.REQUIRED),
        ("cure_min_c", 0),
        ("cure_max_c", 0),
    ),
    _prepare_line,
)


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


def _validate_run(measured: dict[str, Any]) -> None:
    units.require_positive(measured["film_micron"], "film micron")
    if measured["cure_temp_c"] < 0:
        raise ValidationError("cure temperature must not be negative")


record_run = _KIND.run_recorder(
    (("film_micron", line_runs.REQUIRED), ("cure_temp_c", 0)),
    _validate_run,
    lambda row, m: judge_run(row, m["film_micron"], m["cure_temp_c"]),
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
    cleaned = units.clean_code(code, "coating material code")
    units.require_positive(kg, "material kg")
    if cost_cents < 0:
        raise ValidationError("material cost must not be negative")
    return _KIND.record_child(
        store,
        actor,
        child_entity="coating_material",
        closed_what="material",
        line_code=line_code,
        child_code=cleaned,
        detail=f"material={cleaned} kg={kg} cost_cents={cost_cents}",
        fields={
            "used_on": units.date_or_today(used_on, "used on"),
            "kg": kg,
            "cost_cents": cost_cents,
            "notes": notes.strip(),
        },
        table="coating_materials",
        what="coating material",
    )


set_line_status = _KIND.status_setter(specs.COATING_LINE_STATUSES)


def coating_report(store: Store) -> dict[str, Any]:
    """Coated quantity, action runs and material cost per unit
    by line."""
    return line_runs.line_report(
        lines(store),
        "coated_quantity",
        ("material_kg", "material_cost_cents"),
        (
            "code",
            "kind",
            "coated_quantity",
            "action_runs",
            "material_cents_per_unit_milli",
        ),
    )
