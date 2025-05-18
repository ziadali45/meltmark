"""Fettling cells: grinding and trimming castings after
shakeout.

Each cell records its wheel-diameter floor and extraction
velocity floor. A check below either floor fails the cell, and
a failed latest check blocks running status until a later pass
is recorded."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def register_cell(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    wheel_kind: str,
    wheel_diameter_min_mm: int,
    extraction_min_milli_ms: int = 500,
    notes: str = "",
) -> dict[str, Any]:
    """Register one fettling cell with wheel and extraction
    floors."""
    cleaned = clean_code(code, "fettling cell code")
    chosen = specs.check_member(wheel_kind, specs.WHEEL_KINDS, "wheel kind")
    require_positive(wheel_diameter_min_mm, "wheel diameter floor mm")
    require_positive(extraction_min_milli_ms, "extraction floor milli m/s")
    store.insert_audited(
        actor,
        "fettling_cell",
        cleaned,
        f"wheel={chosen} diameter_min_mm={wheel_diameter_min_mm}",
        "fettling_cells",
        {
            "code": cleaned,
            "name": clean_text(name, "cell name"),
            "status": "standby",
            "wheel_kind": chosen,
            "wheel_diameter_min_mm": wheel_diameter_min_mm,
            "extraction_min_milli_ms": extraction_min_milli_ms,
            "notes": notes.strip(),
        },
        "fettling cell",
    )
    return cell(store, cleaned)


def _with_checks(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "wheel_checks", "cell_id", "checks", "checked_on, code")
    store.attach_children(rows, "fettling_shifts", "cell_id", "shifts", "worked_on, code")
    for row in rows:
        checks = row["checks"]
        latest = checks[-1] if checks else None
        row["check_count"] = len(checks)
        row["latest_result"] = latest["result"] if latest else None
        row["latest_wheel_diameter_mm"] = latest["wheel_diameter_mm"] if latest else None
        row["fettled_quantity"] = sum(int(s["quantity"]) for s in row["shifts"])
        row["fettling_minutes"] = sum(int(s["minutes"]) for s in row["shifts"])
        row["minutes_per_unit_milli"] = (
            row["fettling_minutes"] * 1000 // row["fettled_quantity"]
            if row["fettled_quantity"]
            else None
        )
    return rows


def cell(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM fettling_cells WHERE code = ?", code, "fettling cell", "cell code"
    )
    return _with_checks(store, [row])[0]


def cells(store: Store, wheel_kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM fettling_cells",
        [
            specs.member_filter("wheel_kind = ?", wheel_kind, specs.WHEEL_KINDS, "wheel kind"),
            specs.member_filter("status = ?", status, specs.FETTLING_CELL_STATUSES, "status"),
        ],
        "code",
    )
    return _with_checks(store, rows)


def judge_check(
    row: dict[str, Any], wheel_diameter_mm: int, extraction_milli_ms: int
) -> tuple[str, list[str]]:
    """Result for one wheel and extraction check."""
    flags: list[str] = []
    if wheel_diameter_mm < int(row["wheel_diameter_min_mm"]):
        flags.append("wheel_diameter")
    if extraction_milli_ms and extraction_milli_ms < int(row["extraction_min_milli_ms"]):
        flags.append("extraction")
    if flags:
        return "fail", flags
    if wheel_diameter_mm < int(row["wheel_diameter_min_mm"]) * 11 // 10:
        return "watch", ["wheel_watch"]
    if extraction_milli_ms and extraction_milli_ms < int(row["extraction_min_milli_ms"]) * 6 // 5:
        return "watch", ["extraction_watch"]
    return "pass", flags


def record_check(
    store: Store,
    actor: str | None,
    code: str,
    cell_code: str,
    wheel_diameter_mm: int,
    extraction_milli_ms: int = 0,
    checked_on: str | None = None,
) -> dict[str, Any]:
    """Record one wheel and extraction check; the result derives
    from the cell's recorded floors."""
    cleaned = clean_code(code, "wheel check code")
    require_positive(wheel_diameter_mm, "wheel diameter mm")
    if extraction_milli_ms < 0:
        raise ValidationError("extraction velocity must not be negative")
    day = date_or_today(checked_on, "checked on")
    with store.audited(actor, "wheel_check", "fettling_cell", cell_code) as entry:
        row = cell(store, cell_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"fettling cell {row['code']} is retired; checks closed")
        result, flags = judge_check(row, wheel_diameter_mm, extraction_milli_ms)
        entry.detail = f"check={cleaned} diameter_mm={wheel_diameter_mm} result={result}"
        store.insert_audited_row(
            entry,
            "wheel_checks",
            {
                "code": cleaned,
                "cell_id": row["id"],
                "checked_on": day,
                "wheel_diameter_mm": wheel_diameter_mm,
                "extraction_milli_ms": extraction_milli_ms,
                "result": result,
            },
            "wheel check",
            cleaned,
        )
    outcome = cell(store, cell_code)
    outcome["recorded_check"] = {"code": cleaned, "result": result, "flags": flags}
    return outcome


def record_shift(
    store: Store,
    actor: str | None,
    code: str,
    cell_code: str,
    part_number: str,
    quantity: int,
    minutes: int,
    worked_on: str | None = None,
) -> dict[str, Any]:
    """Record one fettling shift output for a cell."""
    cleaned = clean_code(code, "fettling shift code")
    require_positive(quantity, "quantity")
    require_positive(minutes, "minutes")
    day = date_or_today(worked_on, "worked on")
    with store.audited(actor, "fettling_shift", "fettling_cell", cell_code) as entry:
        row = cell(store, cell_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"fettling cell {row['code']} is retired; shifts closed")
        entry.detail = f"shift={cleaned} part={part_number.strip()} quantity={quantity}"
        store.insert_audited_row(
            entry,
            "fettling_shifts",
            {
                "code": cleaned,
                "cell_id": row["id"],
                "part_number": clean_text(part_number, "part number"),
                "quantity": quantity,
                "minutes": minutes,
                "worked_on": day,
            },
            "fettling shift",
            cleaned,
        )
    return cell(store, cell_code)


def set_cell_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a cell between running, standby, maintenance and
    retired. A failed latest check blocks running; retired is
    terminal."""
    chosen = specs.check_member(status, specs.FETTLING_CELL_STATUSES, "status")
    with store.audited(actor, "fettling_cell_status", "fettling_cell", code) as entry:
        row = cell(store, code)
        entry.code = row["code"]
        if row["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"fettling cell {row['code']} is retired; status is final")
        if chosen == "running" and row["latest_result"] == "fail":
            raise ConflictError(
                f"fettling cell {row['code']} failed its latest wheel check; "
                "record a passing check before running"
            )
        entry.detail = f"status {row['status']} -> {chosen}"
        store.conn.execute("UPDATE fettling_cells SET status = ? WHERE id = ?", (chosen, row["id"]))
    return cell(store, code)


def fettling_report(store: Store) -> dict[str, Any]:
    """Fettled quantity, minutes per unit and failed cells."""
    rows = cells(store)
    return {
        "cells": len(rows),
        "fettled_quantity": sum(int(row["fettled_quantity"]) for row in rows),
        "fettling_minutes": sum(int(row["fettling_minutes"]) for row in rows),
        "failed_cells": [row["code"] for row in rows if row["latest_result"] == "fail"],
        "per_cell": [
            {
                "code": row["code"],
                "wheel_kind": row["wheel_kind"],
                "latest_result": row["latest_result"],
                "minutes_per_unit_milli": row["minutes_per_unit_milli"],
            }
            for row in rows
        ],
    }
