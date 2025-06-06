"""Dispatch yard: loading bays where finished castings leave.

Each bay records its vehicle weight limit. A loading above the
limit, or with a failed restraint check, is flagged so the
vehicle is corrected before it leaves; bay safety checks are
tracked per bay."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def register_bay(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    weight_limit_kg: int,
    notes: str = "",
) -> dict[str, Any]:
    """Register one dispatch loading bay with its weight limit."""
    cleaned = clean_code(code, "dispatch bay code")
    require_positive(weight_limit_kg, "bay weight limit kg")
    store.insert_audited(
        actor,
        "dispatch_bay",
        cleaned,
        f"weight_limit_kg={weight_limit_kg}",
        "dispatch_bays",
        {
            "code": cleaned,
            "name": clean_text(name, "bay name"),
            "status": "open",
            "weight_limit_kg": weight_limit_kg,
            "notes": notes.strip(),
        },
        "dispatch bay",
    )
    return bay(store, cleaned)


def _with_loadings(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "loadings", "bay_id", "loadings", "loaded_on, code")
    store.attach_children(rows, "bay_checks", "bay_id", "checks", "checked_on, code")
    for row in rows:
        loadings = row["loadings"]
        row["loading_count"] = len(loadings)
        row["loaded_weight_kg"] = sum(int(item["weight_kg"]) for item in loadings)
        row["loaded_quantity"] = sum(int(item["quantity"]) for item in loadings)
        row["action_loadings"] = sum(1 for item in loadings if item["verdict"] == "action_required")
        checks = row["checks"]
        row["latest_check_result"] = checks[-1]["result"] if checks else None
    return rows


def bay(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM dispatch_bays WHERE code = ?", code, "dispatch bay", "bay code"
    )
    return _with_loadings(store, [row])[0]


def bays(store: Store, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM dispatch_bays",
        [specs.member_filter("status = ?", status, specs.BAY_STATUSES, "status")],
        "code",
    )
    return _with_loadings(store, rows)


def judge_loading(row: dict[str, Any], weight_kg: int, restraint: str) -> tuple[str, list[str]]:
    """Verdict for one vehicle loading at a bay."""
    flags: list[str] = []
    if weight_kg > int(row["weight_limit_kg"]):
        flags.append("weight_limit")
    if restraint == "fail":
        flags.append("restraint")
    if flags:
        return "action_required", flags
    if weight_kg > int(row["weight_limit_kg"]) * 9 // 10:
        return "watch", ["weight_watch"]
    return "within", flags


def record_loading(
    store: Store,
    actor: str | None,
    code: str,
    bay_code: str,
    vehicle_ref: str,
    weight_kg: int,
    restraint: str,
    quantity: int = 0,
    loaded_on: str | None = None,
) -> dict[str, Any]:
    """Record one vehicle loading; weight and restraint are
    judged against the bay's recorded limit."""
    cleaned = clean_code(code, "loading code")
    chosen = specs.check_member(restraint, specs.RESTRAINT_RESULTS, "restraint")
    require_positive(weight_kg, "loaded weight kg")
    if quantity < 0:
        raise ValidationError("loaded quantity must not be negative")
    day = date_or_today(loaded_on, "loaded on")
    with store.audited(actor, "loading", "dispatch_bay", bay_code) as entry:
        row = bay(store, bay_code)
        entry.code = row["code"]
        if row["status"] != "open":
            raise ConflictError(f"dispatch bay {row['code']} is {row['status']}; loadings closed")
        verdict, flags = judge_loading(row, weight_kg, chosen)
        entry.detail = f"loading={cleaned} vehicle={vehicle_ref.strip()} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "loadings",
            {
                "code": cleaned,
                "bay_id": row["id"],
                "vehicle_ref": clean_text(vehicle_ref, "vehicle reference"),
                "loaded_on": day,
                "weight_kg": weight_kg,
                "quantity": quantity,
                "restraint": chosen,
                "verdict": verdict,
            },
            "loading",
            cleaned,
        )
    result = bay(store, bay_code)
    result["recorded_loading"] = {"code": cleaned, "verdict": verdict, "flags": flags}
    return result


def record_bay_check(
    store: Store,
    actor: str | None,
    code: str,
    bay_code: str,
    result: str,
    checked_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one bay safety check."""
    cleaned = clean_code(code, "bay check code")
    chosen = specs.check_member(result, specs.RESTRAINT_RESULTS, "result")
    day = date_or_today(checked_on, "checked on")
    with store.audited(actor, "bay_check", "dispatch_bay", bay_code) as entry:
        row = bay(store, bay_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"dispatch bay {row['code']} is retired; checks closed")
        entry.detail = f"check={cleaned} result={chosen}"
        store.insert_audited_row(
            entry,
            "bay_checks",
            {
                "code": cleaned,
                "bay_id": row["id"],
                "checked_on": day,
                "result": chosen,
                "notes": notes.strip(),
            },
            "bay check",
            cleaned,
        )
    return bay(store, bay_code)


def set_bay_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Open, close, maintain or retire one dispatch bay. A
    retired bay is terminal."""
    chosen = specs.check_member(status, specs.BAY_STATUSES, "status")
    with store.audited(actor, "dispatch_bay_status", "dispatch_bay", code) as entry:
        row = bay(store, code)
        entry.code = row["code"]
        if row["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"dispatch bay {row['code']} is retired; status is final")
        entry.detail = f"status {row['status']} -> {chosen}"
        store.conn.execute("UPDATE dispatch_bays SET status = ? WHERE id = ?", (chosen, row["id"]))
    return bay(store, code)


def dispatch_report(store: Store) -> dict[str, Any]:
    """Loaded weight, action loadings and failed bay checks."""
    rows = bays(store)
    return {
        "bays": len(rows),
        "loaded_weight_kg": sum(int(row["loaded_weight_kg"]) for row in rows),
        "loaded_quantity": sum(int(row["loaded_quantity"]) for row in rows),
        "action_loadings": sum(int(row["action_loadings"]) for row in rows),
        "failed_checks": [row["code"] for row in rows if row["latest_check_result"] == "fail"],
        "per_bay": [
            {
                "code": row["code"],
                "status": row["status"],
                "loaded_weight_kg": row["loaded_weight_kg"],
                "action_loadings": row["action_loadings"],
            }
            for row in rows
        ],
    }
