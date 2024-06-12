"""Traceability: one heat, lot or order expanded into its full chain —
order -> heat -> pours/ladles -> molds -> lots -> route, treatment,
inspections and nonconformances. Each level is one set-based query keyed
by the ids of the level above; there are no per-row queries."""

import json
from typing import Any

from meltmark.errors import NotFoundError, ValidationError
from meltmark.store import Store
from meltmark.units import clean_code


def _by_ids(store: Store, sql: str, ids: list[int]) -> list[dict[str, Any]]:
    if not ids:
        return []
    return store.rows(sql, (json.dumps(ids),))


def _group(rows: list[dict[str, Any]], key: str) -> dict[int, list[dict[str, Any]]]:
    grouped: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(row[key], []).append(row)
    return grouped


def _trace_molds(store: Store, kind: str, code: str) -> list[dict[str, Any]]:
    """Molds in the traced chain, distinguishing a real entity with no
    molds yet from a typo."""
    mold_filter = {
        "heat": "h.code = ?",
        "lot": "l.code = ?",
        "order": "o.code = ?",
    }[kind]
    molds = store.rows(
        "SELECT m.id, m.code, m.status, m.cavities, "
        "m.cavities * m.casting_g + m.gating_g + m.riser_g AS required_g, m.poured_g, "
        "o.code AS order_code, o.part_number, a.code AS alloy_code, "
        "h.id AS heat_id, h.code AS heat_code, l.id AS lot_id, l.code AS lot_code "
        "FROM molds m JOIN orders o ON o.id = m.order_id "
        "JOIN alloys a ON a.id = o.alloy_id "
        "LEFT JOIN heats h ON h.id = m.heat_id "
        "LEFT JOIN lots l ON l.mold_id = m.id "
        f"WHERE {mold_filter} ORDER BY m.code",
        (code,),
    )
    if not molds:
        exists = store.one(
            {
                "heat": "SELECT id FROM heats WHERE code = ?",
                "lot": "SELECT id FROM lots WHERE code = ?",
                "order": "SELECT id FROM orders WHERE code = ?",
            }[kind],
            (code,),
        )
        if exists is None:
            raise NotFoundError(f"{kind} not found: {code}")
    return molds


def _lot_children(
    store: Store, lot_ids: list[int]
) -> tuple[
    dict[int, dict[str, Any]],
    dict[int, list[dict[str, Any]]],
    dict[int, list[dict[str, Any]]],
    dict[int, list[dict[str, Any]]],
]:
    """Lots by id with their inspections, nonconformances and treatment
    cycles grouped by lot, one set-based query per level."""
    lots = {
        row["id"]: row
        for row in _by_ids(
            store,
            "SELECT id, code, status, quantity_good, quantity_scrap, scrap_reason "
            "FROM lots WHERE id IN (SELECT value FROM json_each(?))",
            lot_ids,
        )
    }
    inspections = _group(
        _by_ids(
            store,
            "SELECT i.lot_id, i.code, i.status, i.decision_reason, p.code AS plan_code "
            "FROM inspections i JOIN inspection_plans p ON p.id = i.plan_id "
            "WHERE i.lot_id IN (SELECT value FROM json_each(?)) ORDER BY i.code",
            lot_ids,
        ),
        "lot_id",
    )
    ncrs = _group(
        _by_ids(
            store,
            "SELECT lot_id, code, reason_code, severity, status, disposition "
            "FROM nonconformances WHERE lot_id IN (SELECT value FROM json_each(?)) "
            "ORDER BY code",
            lot_ids,
        ),
        "lot_id",
    )
    cycles = _group(
        _by_ids(
            store,
            "SELECT tc.lot_id, tc.code, tc.kind, tc.status, tc.hardness_hb, "
            "u.code AS unit_code FROM treatment_cycles tc "
            "JOIN treatment_units u ON u.id = tc.unit_id "
            "WHERE tc.lot_id IN (SELECT value FROM json_each(?)) ORDER BY tc.code",
            lot_ids,
        ),
        "lot_id",
    )
    return lots, inspections, ncrs, cycles


def trace(
    store: Store,
    heat_code: str | None = None,
    lot_code: str | None = None,
    order_code: str | None = None,
) -> dict[str, Any]:
    selectors = [
        ("heat", heat_code),
        ("lot", lot_code),
        ("order", order_code),
    ]
    chosen = [(kind, code) for kind, code in selectors if code]
    if len(chosen) != 1:
        raise ValidationError("trace needs exactly one of --heat, --lot or --order")
    kind, raw_code = chosen[0]
    code = clean_code(raw_code, f"{kind} code")

    molds = _trace_molds(store, kind, code)
    if not molds:
        return {"selector": {kind: code}, "heats": [], "molds": []}

    heat_ids = sorted({m["heat_id"] for m in molds if m["heat_id"] is not None})
    lot_ids = sorted({m["lot_id"] for m in molds if m["lot_id"] is not None})
    heats = _by_ids(
        store,
        "SELECT h.id, h.code, h.status, f.code AS furnace_code, a.code AS alloy_code, "
        "h.poured_g, h.good_g, h.returns_g FROM heats h "
        "JOIN furnaces f ON f.id = h.furnace_id JOIN alloys a ON a.id = h.alloy_id "
        "WHERE h.id IN (SELECT value FROM json_each(?)) ORDER BY h.code",
        heat_ids,
    )
    pours = _group(
        _by_ids(
            store,
            "SELECT p.heat_id, p.code, p.status, p.initial_temp_c, p.leftover_g, "
            "la.code AS ladle_code FROM pours p JOIN ladles la ON la.id = p.ladle_id "
            "WHERE p.heat_id IN (SELECT value FROM json_each(?)) ORDER BY p.code",
            heat_ids,
        ),
        "heat_id",
    )
    lots, inspections, ncrs, cycles = _lot_children(store, lot_ids)

    for mold in molds:
        lot = lots.get(mold["lot_id"]) if mold["lot_id"] is not None else None
        if lot is not None:
            lot["inspections"] = inspections.get(lot["id"], [])
            lot["nonconformances"] = ncrs.get(lot["id"], [])
            lot["treatment_cycles"] = cycles.get(lot["id"], [])
        mold["lot"] = lot
    molds_by_heat = _group([m for m in molds if m["heat_id"] is not None], "heat_id")
    for heat in heats:
        heat["pours"] = pours.get(heat["id"], [])
        heat["molds"] = molds_by_heat.get(heat["id"], [])
    return {
        "selector": {kind: code},
        "heats": heats,
        "molds_without_heat": [m for m in molds if m["heat_id"] is None],
    }


def completeness_report(store: Store) -> dict[str, Any]:
    """Every lot checked for the links a recall would need: heat,
    lab reading, inspection, and shipment once shipped. A lot with
    no heat is the critical gap: its chemistry can never be proven."""
    rows = store.rows(
        "SELECT l.code AS lot_code, l.status, h.code AS heat_code, "
        "(SELECT COUNT(*) FROM inspections i WHERE i.lot_id = l.id) "
        "AS inspections, "
        "(SELECT COUNT(*) FROM shipment_lines sl WHERE sl.lot_id = l.id) "
        "AS shipment_lines, "
        "(SELECT COUNT(*) FROM spectrometer_readings sr "
        "WHERE sr.heat_id = l.heat_id) AS lab_readings "
        "FROM lots l LEFT JOIN heats h ON h.id = l.heat_id ORDER BY l.code"
    )
    gaps = []
    complete = 0
    for row in rows:
        missing = []
        if row["heat_code"] is None:
            missing.append("heat")
        elif not row["lab_readings"]:
            missing.append("lab_reading")
        if not row["inspections"]:
            missing.append("inspection")
        if row["status"] in ("shipped", "completed") and not row["shipment_lines"]:
            missing.append("shipment")
        if missing:
            gaps.append({"lot_code": row["lot_code"], "missing": missing})
        else:
            complete += 1
    total = len(rows)
    return {
        "lots": total,
        "complete": complete,
        "completeness_bp": complete * 10_000 // total if total else None,
        "gaps": gaps,
        "lots_without_heat": [gap["lot_code"] for gap in gaps if "heat" in gap["missing"]],
    }
