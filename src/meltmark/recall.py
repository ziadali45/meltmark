"""Recall scope and mock-recall drills: forward trace from a lot,
heat or charge material lot to the customers who received castings
from it, reconciling shipped, stocked, quarantined and unaccounted
quantities against what was made.

Every figure is counted from recorded rows; a quantity that cannot
be accounted for is reported as unaccounted, never assumed scrapped."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, NotFoundError
from meltmark.store import Store, utc_now


def _lots_where(store: Store, clause: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
    return store.rows(
        "SELECT l.id, l.code, l.quantity_good, l.quantity_scrap, l.status, "
        "o.code AS order_code, o.part_number, o.revision, "
        "c.code AS customer_code, h.code AS heat_code "
        "FROM lots l JOIN orders o ON o.id = l.order_id "
        "JOIN customers c ON c.id = o.customer_id "
        f"LEFT JOIN heats h ON h.id = l.heat_id WHERE {clause} ORDER BY l.code",
        params,
    )


def _shipments_for_lots(store: Store, lot_ids: list[int]) -> list[dict[str, Any]]:
    if not lot_ids:
        return []
    marks = ", ".join("?" for _ in lot_ids)
    return store.rows(
        "SELECT s.code AS shipment_code, s.status, s.dispatched_at, "
        "cu.code AS customer_code, l.code AS lot_code, sl.quantity "
        "FROM shipment_lines sl JOIN shipments s ON s.id = sl.shipment_id "
        "JOIN customers cu ON cu.id = s.customer_id "
        f"JOIN lots l ON l.id = sl.lot_id WHERE sl.lot_id IN ({marks}) "
        "ORDER BY s.code, l.code",
        tuple(lot_ids),
    )


def _stock_for_lots(store: Store, lot_ids: list[int]) -> list[dict[str, Any]]:
    if not lot_ids:
        return []
    marks = ", ".join("?" for _ in lot_ids)
    return store.rows(
        "SELECT f.code AS stock_code, l.code AS lot_code, b.code AS bin_code, "
        "f.quantity, f.status FROM finished_stock f "
        "JOIN lots l ON l.id = f.lot_id "
        f"JOIN warehouse_bins b ON b.id = f.bin_id WHERE f.lot_id IN ({marks}) "
        "ORDER BY f.code",
        tuple(lot_ids),
    )


def _reconcile(
    lots: list[dict[str, Any]],
    shipments: list[dict[str, Any]],
    stock: list[dict[str, Any]],
) -> dict[str, Any]:
    made = sum(int(lot["quantity_good"]) for lot in lots)
    shipped = sum(int(line["quantity"]) for line in shipments if line["status"] != "draft")
    stocked = sum(int(row["quantity"]) for row in stock if row["status"] == "available")
    quarantined = sum(int(row["quantity"]) for row in stock if row["status"] == "quarantined")
    return {
        "quantity_made": made,
        "quantity_shipped": shipped,
        "quantity_stocked": stocked,
        "quantity_quarantined": quarantined,
        "quantity_unaccounted": made - shipped - stocked - quarantined,
        "affected_customers": sorted({line["customer_code"] for line in shipments}),
    }


def recall_scope(store: Store, scope_kind: str, scope_ref: str) -> dict[str, Any]:
    """Everything a recall of this lot, heat or material lot touches:
    lots made, shipments and customers reached, stock still held, and
    the quantity reconciliation a drill is judged on."""
    kind = specs.check_member(scope_kind, specs.RECALL_SCOPES, "recall scope")
    ref = scope_ref.strip()
    if kind == "lot":
        lots = _lots_where(store, "l.code = ?", (ref,))
    elif kind == "heat":
        lots = _lots_where(store, "h.code = ?", (ref,))
    else:
        lots = _lots_where(
            store,
            "l.heat_id IN (SELECT heat_id FROM material_consumptions mc "
            "JOIN material_lots ml ON ml.id = mc.lot_id WHERE ml.code = ?)",
            (ref,),
        )
    if not lots:
        raise NotFoundError(f"no lots found for {kind} {ref}")
    lot_ids = [int(lot["id"]) for lot in lots]
    shipments = _shipments_for_lots(store, lot_ids)
    stock = _stock_for_lots(store, lot_ids)
    returns = store.rows(
        "SELECT r.code AS return_code, r.status, rl.quantity, rl.disposition, "
        "l.code AS lot_code FROM return_lines rl "
        "JOIN customer_returns r ON r.id = rl.return_id "
        "JOIN shipment_lines sl ON sl.id = rl.shipment_line_id "
        f"JOIN lots l ON l.id = sl.lot_id WHERE sl.lot_id IN ({', '.join('?' for _ in lot_ids)}) "
        "ORDER BY r.code",
        tuple(lot_ids),
    )
    return {
        "scope_kind": kind,
        "scope_ref": ref,
        "lots": [{key: lot[key] for key in lot if key != "id"} for lot in lots],
        "shipments": shipments,
        "finished_stock": stock,
        "returns": returns,
        "reconciliation": _reconcile(lots, shipments, stock),
    }


def start_drill(
    store: Store,
    actor: str | None,
    code: str,
    scope_kind: str,
    scope_ref: str,
    started_at: str | None = None,
) -> dict[str, Any]:
    """Open a mock-recall drill against a scope that must resolve to
    real lots; the clock starts at the recorded start time."""
    from meltmark.units import clean_code, parse_moment

    code = clean_code(code, "drill code")
    kind = specs.check_member(scope_kind, specs.RECALL_SCOPES, "recall scope")
    recall_scope(store, kind, scope_ref)
    started = parse_moment(started_at, "started at") if started_at else None
    with store.audited(actor, "recall_drill_start", "recall_drill", code) as entry:
        entry.detail = f"{kind} {scope_ref.strip()}"
        store.insert_unique(
            "INSERT INTO recall_drills (code, scope_kind, scope_ref, started_at, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                code, kind, scope_ref.strip(),
                started.isoformat() if started else utc_now(), entry.actor, utc_now(),
            ),
            "recall drill",
            code,
        )  # fmt: skip
    return get_drill(store, code)


def _with_elapsed(row: dict[str, Any]) -> dict[str, Any]:
    if row["completed_at"]:
        from meltmark.units import parse_moment

        started = parse_moment(row["started_at"], "started at")
        completed = parse_moment(row["completed_at"], "completed at")
        row["elapsed_minutes"] = int((completed - started).total_seconds() // 60)
    else:
        row["elapsed_minutes"] = None
    return row


def get_drill(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM recall_drills WHERE code = ?", code, "recall drill", "drill code"
    )
    return _with_elapsed(row)


def list_drills(store: Store, status: str | None = None) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT * FROM recall_drills",
        [specs.member_filter("status = ?", status, specs.RECALL_STATUSES, "status")],
        "started_at, code",
    )
    return [_with_elapsed(row) for row in rows]


def complete_drill(
    store: Store,
    actor: str | None,
    code: str,
    findings: str = "",
    completed_at: str | None = None,
) -> dict[str, Any]:
    """Close a drill with the reconciliation counted at completion.
    Any unaccounted quantity fails the drill: a mock recall that
    cannot find every casting has found a real gap."""
    from meltmark.units import parse_moment

    with store.audited(actor, "recall_drill_complete", "recall_drill", code) as entry:
        drill = get_drill(store, code)
        if drill["status"] != "open":
            raise ConflictError(f"drill {drill['code']} is {drill['status']}, not open")
        scope = recall_scope(store, drill["scope_kind"], drill["scope_ref"])
        recon = scope["reconciliation"]
        status = "failed" if recon["quantity_unaccounted"] else "completed"
        completed = parse_moment(completed_at, "completed at") if completed_at else None
        entry.code = drill["code"]
        entry.detail = f"{status} unaccounted={recon['quantity_unaccounted']}"
        store.conn.execute(
            "UPDATE recall_drills SET status = ?, completed_at = ?, "
            "affected_customers = ?, quantity_shipped = ?, quantity_stocked = ?, "
            "quantity_unaccounted = ?, findings = ? WHERE id = ?",
            (
                status, completed.isoformat() if completed else utc_now(),
                len(recon["affected_customers"]), recon["quantity_shipped"],
                recon["quantity_stocked"] + recon["quantity_quarantined"],
                recon["quantity_unaccounted"], findings.strip(), drill["id"],
            ),
        )  # fmt: skip
    return get_drill(store, code)


def recall_report(store: Store) -> dict[str, Any]:
    """Drill history: pass rate, slowest completion, open drills."""
    drills = list_drills(store)
    completed = [d for d in drills if d["status"] in ("completed", "failed")]
    passed = [d for d in drills if d["status"] == "completed"]
    elapsed = [d["elapsed_minutes"] for d in completed if d["elapsed_minutes"] is not None]
    return {
        "drills_total": len(drills),
        "open": [d["code"] for d in drills if d["status"] == "open"],
        "completed": len(passed),
        "failed": [d["code"] for d in drills if d["status"] == "failed"],
        "pass_rate_bp": len(passed) * 10_000 // len(completed) if completed else None,
        "slowest_minutes": max(elapsed) if elapsed else None,
        "last_drill_on": drills[-1]["started_at"] if drills else None,
    }
