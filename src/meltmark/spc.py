"""Statistical process control: control-chart series for chemistry,
hardness and dimensions, with exact Decimal statistics.

Values are stored as integer milli-units of the series unit (ppm,
Brinell, micrometres scaled by the caller). Mean, sample sigma, Cp and
Cpk are computed with Decimal so reported capability never depends on
binary floating-point rounding.
"""

from typing import Any

from meltmark import alloys, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text

_SELECT = (
    "SELECT s.*, a.code AS alloy_code, COUNT(p.id) AS points "
    "FROM spc_series s LEFT JOIN alloys a ON a.id = s.alloy_id "
    "LEFT JOIN spc_points p ON p.series_id = s.id "
)


def create_series(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    unit: str = "",
    alloy_code: str | None = None,
    part_number: str = "",
    lsl_milli: int | None = None,
    usl_milli: int | None = None,
    target_milli: int | None = None,
) -> dict[str, Any]:
    """Declare a control-chart series. Specification limits are optional
    individually (one-sided specs exist), but a lower limit above the
    upper limit is refused as a data-entry error. Limits and target are
    milli-units of the series unit, matching the points recorded later,
    so capability arithmetic needs no unit conversion anywhere."""
    code = clean_code(code, "SPC series code")
    name = clean_text(name, "SPC series name")
    kind = specs.check_member(kind, specs.SPC_KINDS, "SPC kind")
    if len(unit.strip()) > 32:
        raise ValidationError(f"SPC unit is too long (max 32 characters): {unit!r}")
    if lsl_milli is not None and usl_milli is not None and lsl_milli >= usl_milli:
        raise ValidationError(f"lower spec limit {lsl_milli} must be below upper limit {usl_milli}")
    if target_milli is not None and lsl_milli is not None and target_milli < lsl_milli:
        raise ValidationError("target is below the lower spec limit")
    if target_milli is not None and usl_milli is not None and target_milli > usl_milli:
        raise ValidationError("target is above the upper spec limit")
    with store.audited(actor, "create", "spc_series", code) as entry:
        entry.detail = f"spc kind={kind}"
        alloy_id = alloys.require_alloy(store, alloy_code)["id"] if alloy_code else None
        store.insert_unique(
            "INSERT INTO spc_series (code, name, kind, alloy_id, part_number, "
            "unit, lsl_milli, usl_milli, target_milli, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                name,
                kind,
                alloy_id,
                part_number.strip(),
                unit.strip(),
                lsl_milli,
                usl_milli,
                target_milli,
                utc_now(),
            ),
            "SPC series",
            code,
        )
    return get_series(store, code)


def get_series(store: Store, code: str) -> dict[str, Any]:
    series_code = clean_code(code, "SPC series code")
    return store.one_or_raise(
        _SELECT + "WHERE s.code = ? GROUP BY s.id", (series_code,), "SPC series", series_code
    )


def list_series(
    store: Store,
    kind: str | None = None,
    alloy_code: str | None = None,
    part_number: str | None = None,
) -> list[dict[str, Any]]:
    kind_filter = specs.check_member(kind, specs.SPC_KINDS, "SPC kind") if kind else None
    alloy_filter = clean_code(alloy_code, "alloy code") if alloy_code else None
    part_filter = part_number.strip() if part_number else None
    return store.rows(
        _SELECT + "WHERE (? IS NULL OR s.kind = ?) AND (? IS NULL OR a.code = ?) "
        "AND (? IS NULL OR s.part_number = ?) GROUP BY s.id ORDER BY s.code",
        (kind_filter, kind_filter, alloy_filter, alloy_filter, part_filter, part_filter),
    )


def retire_series(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.audited(actor, "retire", "spc_series", code) as entry:
        series = get_series(store, code)
        entry.code = series["code"]
        if series["status"] == "retired":
            raise ConflictError(f"SPC series {series['code']} is already retired")
        store.conn.execute("UPDATE spc_series SET status = 'retired' WHERE id = ?", (series["id"],))
    return get_series(store, series["code"])


def series_by_kind(store: Store) -> list[dict[str, Any]]:
    """Series and point counts grouped by kind, aggregated in SQL."""
    return store.rows(
        "SELECT s.kind AS series_kind, COUNT(DISTINCT s.id) AS series_count, "
        "COUNT(p.id) AS point_count FROM spc_series s "
        "LEFT JOIN spc_points p ON p.series_id = s.id "
        "GROUP BY s.kind ORDER BY s.kind"
    )
