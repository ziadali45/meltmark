"""Import SPC points from records the foundry already keeps: spectrometer
chemistry readings and inspection results. Imported values are scaled
to milli-units (ppm, HB and micrometres each times 1000) and carry
deterministic point codes, so re-importing skips what already landed
instead of double-counting a measurement.
"""

from typing import Any

from meltmark import spc, spc_stats, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now


def _import_rows(
    store: Store,
    actor: str | None,
    series: dict[str, Any],
    rows: list[dict[str, Any]],
    source_label: str,
) -> dict[str, Any]:
    if series["status"] == "retired":
        raise ConflictError(f"SPC series {series['code']} is retired")
    imported = 0
    skipped = 0
    with store.audited(actor, "import_points", "spc_series", series["code"]) as entry:
        existing = {
            row["code"]
            for row in store.rows(
                "SELECT code FROM spc_points WHERE series_id = ?", (series["id"],)
            )
        }
        for row in rows:
            point_code = row["point_code"]
            if point_code in existing:
                skipped += 1
                continue
            store.conn.execute(
                "INSERT INTO spc_points (code, series_id, value_milli, "
                "measured_at, source_ref, actor, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    point_code,
                    series["id"],
                    row["value_milli"],
                    row["measured_at"],
                    row["source_ref"],
                    entry.actor,
                    utc_now(),
                ),
            )
            imported += 1
        entry.detail = f"{source_label} imported={imported} skipped={skipped}"
    result = spc_stats.series_statistics(store, series["code"])
    result["imported"] = imported
    result["skipped_existing"] = skipped
    return result


def import_chemistry_points(
    store: Store, actor: str | None, series_code: str, element: str
) -> dict[str, Any]:
    """Pull every spectrometer reading of one element (final samples
    only) into a chemistry series, optionally restricted to the
    series' alloy when it declares one."""
    series = spc.get_series(store, series_code)
    if series["kind"] != "chemistry":
        raise ValidationError(f"series {series['code']} is {series['kind']}, not chemistry")
    checked_element = specs.check_element(element)
    rows = store.rows(
        "SELECT 'SP-' || r.code || '-' || e.element AS point_code, "
        "e.ppm * 1000 AS value_milli, r.taken_at AS measured_at, "
        "h.code AS source_ref FROM spectrometer_readings r "
        "JOIN reading_elements e ON e.reading_id = r.id "
        "JOIN heats h ON h.id = r.heat_id "
        "WHERE e.element = ? AND r.sample_kind = 'final' "
        "AND (? IS NULL OR h.alloy_id = ?) ORDER BY r.taken_at, r.id",
        (checked_element, series["alloy_id"], series["alloy_id"]),
    )
    return _import_rows(store, actor, series, rows, f"chemistry {checked_element}")


def import_inspection_points(
    store: Store, actor: str | None, series_code: str, check_name: str
) -> dict[str, Any]:
    """Pull measured inspection results for one named check into a
    hardness or dimensional series, matching the check kind to the
    series kind so HB never lands on a micrometre chart."""
    series = spc.get_series(store, series_code)
    if series["kind"] not in ("hardness", "dimensional"):
        raise ValidationError(
            f"series {series['code']} is {series['kind']}; "
            "inspection import needs hardness or dimensional"
        )
    name = check_name.strip()
    if not name:
        raise ValidationError("check name must not be blank")
    rows = store.rows(
        "SELECT 'SP-INSP-' || i.id || '-' || c.id AS point_code, "
        "res.measured_value * 1000 AS value_milli, "
        "res.created_at AS measured_at, l.code AS source_ref "
        "FROM inspection_results res "
        "JOIN plan_checks c ON c.id = res.check_id "
        "JOIN inspections i ON i.id = res.inspection_id "
        "JOIN lots l ON l.id = i.lot_id "
        "WHERE c.name = ? AND c.kind = ? AND res.measured_value IS NOT NULL "
        "ORDER BY res.created_at, res.id",
        (name, series["kind"]),
    )
    return _import_rows(store, actor, series, rows, f"inspection {name}")
