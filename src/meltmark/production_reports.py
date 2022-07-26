"""Production reports: yield and scrap by alloy over a period, work in
progress by route step, and furnace/ladle/treatment-unit utilisation.
Aggregation happens in SQL; Python only derives basis points from the
aggregated integers and fills in zero rows for route steps."""

from datetime import timezone
from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_moment


def _bound(text: str | None, what: str) -> str | None:
    if text is None:
        return None
    moment = parse_moment(text, what).astimezone(timezone.utc)
    return moment.isoformat(timespec="seconds")


def yield_scrap(store: Store, since: str | None = None, until: str | None = None) -> dict[str, Any]:
    """Good vs scrap castings by alloy for lots shaken out in [since, until).
    Masses use each mold's snapshotted casting weight, so a later order
    edit cannot rewrite history."""
    start, end = _bound(since, "since"), _bound(until, "until")
    if start and end and start >= end:
        raise ValidationError("since must be before until")
    rows = store.rows(
        "SELECT a.code AS alloy_code, COUNT(l.id) AS lots, "
        "COALESCE(SUM(l.quantity_good), 0) AS good, "
        "COALESCE(SUM(l.quantity_scrap), 0) AS scrap, "
        "COALESCE(SUM(l.quantity_good * m.casting_g), 0) AS good_g, "
        "COALESCE(SUM(l.quantity_scrap * m.casting_g), 0) AS scrap_g, "
        "COALESCE(SUM(m.poured_g), 0) AS poured_g "
        "FROM lots l JOIN molds m ON m.id = l.mold_id "
        "JOIN orders o ON o.id = l.order_id JOIN alloys a ON a.id = o.alloy_id "
        "WHERE (? IS NULL OR l.created_at >= ?) AND (? IS NULL OR l.created_at < ?) "
        "GROUP BY a.code ORDER BY a.code",
        (start, start, end, end),
    )
    for row in rows:
        total = row["good"] + row["scrap"]
        row["scrap_bp"] = row["scrap"] * 10_000 // total if total else 0
        cast_g = row["good_g"] + row["scrap_g"]
        row["casting_yield_bp"] = (
            row["good_g"] * 10_000 // row["poured_g"] if row["poured_g"] else None
        )
        row["gating_riser_g"] = row["poured_g"] - cast_g
    return {"since": start, "until": end, "by_alloy": rows}


def wip_by_step(store: Store) -> dict[str, Any]:
    """Lots and good castings waiting at each route step. Only the latest
    attempt of each step counts, so rework loops never double-count."""
    rows = store.rows(
        "SELECT rs.step, rs.sequence, COUNT(DISTINCT rs.lot_id) AS lots, "
        "COALESCE(SUM(l.quantity_good), 0) AS castings, "
        "SUM(CASE WHEN rs.status = 'in_progress' THEN 1 ELSE 0 END) AS in_progress "
        "FROM route_steps rs JOIN lots l ON l.id = rs.lot_id "
        "WHERE l.status = 'in_route' AND rs.status IN ('pending', 'in_progress') "
        "AND rs.attempt = (SELECT MAX(attempt) FROM route_steps "
        "                  WHERE lot_id = rs.lot_id AND step = rs.step) "
        "AND rs.sequence = (SELECT MIN(sequence) FROM route_steps cur "
        "                   WHERE cur.lot_id = rs.lot_id "
        "                   AND cur.status IN ('pending', 'in_progress') "
        "                   AND cur.attempt = (SELECT MAX(attempt) FROM route_steps "
        "                                      WHERE lot_id = cur.lot_id "
        "                                      AND step = cur.step)) "
        "GROUP BY rs.step, rs.sequence ORDER BY rs.sequence"
    )
    by_step = {row["step"]: row for row in rows}
    steps = [
        by_step.get(
            step,
            {
                "step": step,
                "sequence": index,
                "lots": 0,
                "castings": 0,
                "in_progress": 0,
            },
        )
        for index, step in enumerate(specs.ROUTE_STEPS)
    ]
    return {"steps": steps}


def utilisation(store: Store) -> dict[str, Any]:
    """Furnace, ladle and treatment-unit use, aggregated in SQL. Lining
    wear is reported as heats against the lining limit in basis points."""
    furnaces = store.rows(
        "SELECT f.code, f.status, f.capacity_g, f.lining_heats, f.lining_limit, "
        "COUNT(h.id) AS heats, COALESCE(SUM(c.mass_g), 0) AS charge_g "
        "FROM furnaces f LEFT JOIN heats h ON h.furnace_id = f.id "
        "LEFT JOIN (SELECT heat_id, SUM(mass_g) AS mass_g FROM charge_lines "
        "           GROUP BY heat_id) c ON c.heat_id = h.id "
        "GROUP BY f.id ORDER BY f.code"
    )
    ladles = store.rows(
        "SELECT l.code, l.status, l.capacity_g, l.lining_heats, l.lining_limit, "
        "COALESCE(p.pours, 0) AS pours, COALESCE(p.leftover_g, 0) AS leftover_g, "
        "COALESCE(pm.molds_poured, 0) AS molds_poured, "
        "COALESCE(pm.poured_g, 0) AS poured_g "
        "FROM ladles l "
        "LEFT JOIN (SELECT ladle_id, COUNT(*) AS pours, "
        "                  COALESCE(SUM(leftover_g), 0) AS leftover_g "
        "           FROM pours WHERE status = 'completed' GROUP BY ladle_id) p "
        "  ON p.ladle_id = l.id "
        "LEFT JOIN (SELECT p2.ladle_id, COUNT(*) AS molds_poured, "
        "                  COALESCE(SUM(pm2.poured_g), 0) AS poured_g "
        "           FROM pour_molds pm2 JOIN pours p2 ON p2.id = pm2.pour_id "
        "           WHERE p2.status = 'completed' GROUP BY p2.ladle_id) pm "
        "  ON pm.ladle_id = l.id "
        "ORDER BY l.code"
    )
    units = store.rows(
        "SELECT u.code, u.kind, u.status, u.max_load_g, "
        "COUNT(tc.id) AS cycles, "
        "COALESCE(SUM(tc.load_g), 0) AS load_g, "
        "COALESCE(SUM(CAST((julianday(tc.actual_end) - julianday(tc.actual_start)) "
        "                  * 1440 AS INTEGER)), 0) AS actual_minutes "
        "FROM treatment_units u "
        "LEFT JOIN treatment_cycles tc ON tc.unit_id = u.id AND tc.status = 'completed' "
        "GROUP BY u.id ORDER BY u.code"
    )
    for row in (*furnaces, *ladles):
        limit = row["lining_limit"]
        row["lining_bp"] = row["lining_heats"] * 10_000 // limit if limit else None
    return {"furnaces": furnaces, "ladles": ladles, "treatment_units": units}
