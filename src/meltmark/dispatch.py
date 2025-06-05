"""Dispatch yard: loading bays where finished castings leave.

Each bay records its vehicle weight limit. A loading above the
limit, or with a failed restraint check, is flagged so the
vehicle is corrected before it leaves; bay safety checks are
tracked per bay."""

from typing import Any

from meltmark import specs
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive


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
