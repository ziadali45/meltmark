"""Shared production-line run recording: coating and shakeout
lines both judge each run against recorded windows, refuse
runs on retired lines, and price material per unit. The
judgement itself stays with each line type; the recording,
refusal and summarising live here once."""

from collections.abc import Callable
from typing import Any

from meltmark.errors import ConflictError
from meltmark.store import Store
from meltmark.units import clean_text

Getter = Callable[[Store, str], dict[str, Any]]


def summarise_runs(row: dict[str, Any], quantity_as: str) -> int:
    """Run count, total quantity and action-required count
    for a line row carrying its runs; returns the quantity."""
    runs = row["runs"]
    quantity = sum(int(run["quantity"]) for run in runs)
    row["run_count"] = len(runs)
    row[quantity_as] = quantity
    row["action_runs"] = sum(1 for run in runs if run["verdict"] == "action_required")
    return quantity


def per_unit_milli(total: int, quantity: int) -> int | None:
    """A total spread over produced units, in milli-units;
    None before anything has been produced."""
    return total * 1000 // quantity if quantity else None


def record_judged_run(
    store: Store,
    actor: str | None,
    *,
    run_entity: str,
    line_entity: str,
    line_what: str,
    get_line: Getter,
    line_code: str,
    run_code: str,
    part_number: str,
    quantity: int,
    run_on: str,
    verdict: str,
    flags: list[str],
    measured: dict[str, Any],
    table: str,
    what: str,
) -> dict[str, Any]:
    """Insert one judged run under audit, refusing retired
    lines, and return the line with the recorded run named."""
    with store.audited(actor, run_entity, line_entity, line_code) as entry:
        row = get_line(store, line_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"{line_what} {row['code']} is retired; runs closed")
        entry.detail = f"run={run_code} quantity={quantity} verdict={verdict}"
        store.insert_audited_row(
            entry,
            table,
            {
                "code": run_code,
                "line_id": row["id"],
                "part_number": clean_text(part_number, "part number"),
                "quantity": quantity,
                "run_on": run_on,
                **measured,
                "verdict": verdict,
            },
            what,
            run_code,
        )
    result = get_line(store, line_code)
    result["recorded_run"] = {"code": run_code, "verdict": verdict, "flags": flags}
    return result


def record_line_child(
    store: Store,
    actor: str | None,
    *,
    child_entity: str,
    line_entity: str,
    line_what: str,
    closed_what: str,
    get_line: Getter,
    line_code: str,
    child_code: str,
    detail: str,
    fields: dict[str, Any],
    table: str,
    what: str,
) -> dict[str, Any]:
    """Insert one material or return record against a line,
    refusing retired lines, and return the line."""
    with store.audited(actor, child_entity, line_entity, line_code) as entry:
        row = get_line(store, line_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"{line_what} {row['code']} is retired; {closed_what} closed")
        entry.detail = detail
        store.insert_audited_row(
            entry, table, {"code": child_code, "line_id": row["id"], **fields}, what, child_code
        )
    return get_line(store, line_code)
