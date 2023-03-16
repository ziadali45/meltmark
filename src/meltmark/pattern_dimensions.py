"""Dimensional checks on patterns and core boxes: declared bands in
integer micrometres and the readings judged against them. A reading
keeps the verdict it earned on the day, even if the band later changes.
"""

from typing import Any

from meltmark import tooling
from meltmark.errors import NotFoundError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date


def define_dimension(
    store: Store,
    actor: str | None,
    tooling_code: str,
    name: str,
    nominal_um: int,
    tolerance_um: int,
) -> dict[str, Any]:
    """Declare a checked dimension on a tool: nominal plus/minus the
    tolerance, both integer micrometres. Redefining replaces the band
    for future readings; past readings keep the verdict they earned."""
    label = clean_text(name, "dimension name")
    if nominal_um <= 0:
        raise ValidationError(f"nominal dimension must be positive, got {nominal_um} um")
    if tolerance_um < 0:
        raise ValidationError(f"tolerance must not be negative, got {tolerance_um} um")
    with store.audited(actor, "define_dimension", "tooling", tooling_code) as entry:
        measured_tool = tooling.get_tooling(store, tooling_code)
        entry.code = measured_tool["code"]
        entry.detail = f"{label} {nominal_um}+/-{tolerance_um}um"
        store.conn.execute(
            "INSERT INTO tooling_dimensions (tooling_id, name, nominal_um, tolerance_um) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (tooling_id, name) DO UPDATE SET "
            "nominal_um = excluded.nominal_um, tolerance_um = excluded.tolerance_um",
            (measured_tool["id"], label, nominal_um, tolerance_um),
        )
    return dimension_status(store, tooling_code, label)


def dimension_status(store: Store, tooling_code: str, name: str) -> dict[str, Any]:
    owner_tool = tooling.get_tooling(store, tooling_code)
    label = clean_text(name, "dimension name")
    row = store.one(
        "SELECT d.*, r.code AS latest_reading_code, r.measured_um AS latest_um, "
        "r.verdict AS latest_verdict, r.measured_on AS latest_on "
        "FROM tooling_dimensions d LEFT JOIN tooling_dimension_readings r ON r.id = ("
        "SELECT id FROM tooling_dimension_readings WHERE dimension_id = d.id "
        "ORDER BY measured_on DESC, id DESC LIMIT 1) "
        "WHERE d.tooling_id = ? AND d.name = ?",
        (owner_tool["id"], label),
    )
    if row is None:
        raise NotFoundError(f"dimension {label!r} not defined on tooling {owner_tool['code']}")
    row["tooling_code"] = owner_tool["code"]
    row["low_um"] = row["nominal_um"] - row["tolerance_um"]
    row["high_um"] = row["nominal_um"] + row["tolerance_um"]
    if row["latest_um"] is not None:
        row["latest_deviation_um"] = row["latest_um"] - row["nominal_um"]
    return row


def record_dimension_reading(
    store: Store,
    actor: str | None,
    code: str,
    tooling_code: str,
    name: str,
    measured_um: int,
    measured_on: str,
) -> dict[str, Any]:
    """Measure one declared dimension. The verdict is judged against the
    band in force now and stored, so later band changes never rewrite
    whether the tool passed on the day."""
    code = clean_code(code, "reading code")
    if measured_um <= 0:
        raise ValidationError(f"measured dimension must be positive, got {measured_um} um")
    measured_day = parse_date(measured_on, "measured on")
    with store.audited(actor, "measure_dimension", "tooling", tooling_code) as entry:
        status = dimension_status(store, tooling_code, name)
        entry.code = status["tooling_code"]
        deviation = measured_um - status["nominal_um"]
        verdict = "pass" if abs(deviation) <= status["tolerance_um"] else "fail"
        entry.detail = f"{status['name']} {measured_um}um {verdict}"
        store.insert_unique(
            "INSERT INTO tooling_dimension_readings "
            "(code, dimension_id, measured_um, verdict, measured_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                status["id"],
                measured_um,
                verdict,
                measured_day.isoformat(),
                entry.actor,
                utc_now(),
            ),
            "dimension reading",
            code,
        )
    result = dimension_status(store, tooling_code, name)
    result["reading_code"] = code
    result["deviation_um"] = deviation
    result["verdict"] = verdict
    return result


def list_dimensions(store: Store, tooling_code: str) -> list[dict[str, Any]]:
    listed_tool = tooling.get_tooling(store, tooling_code)
    rows = store.rows(
        "SELECT d.*, r.measured_um AS latest_um, r.verdict AS latest_verdict, "
        "r.measured_on AS latest_on FROM tooling_dimensions d "
        "LEFT JOIN tooling_dimension_readings r ON r.id = ("
        "SELECT id FROM tooling_dimension_readings WHERE dimension_id = d.id "
        "ORDER BY measured_on DESC, id DESC LIMIT 1) "
        "WHERE d.tooling_id = ? ORDER BY d.name",
        (listed_tool["id"],),
    )
    for row in rows:
        row["tooling_code"] = listed_tool["code"]
        row["low_um"] = row["nominal_um"] - row["tolerance_um"]
        row["high_um"] = row["nominal_um"] + row["tolerance_um"]
    return rows
