"""Lubrication points: bearings, gearboxes and slideways each
with a named lubricant, a dose and an interval.

The register answers three questions without a walk-round:
which points are past their interval, which were found dry or
contaminated at the last visit, and how much of each lubricant
the plant actually consumes. A point never visited is listed
as such, not assumed serviced."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    date_or_today,
    due_after,
    overdue_entry,
    require_positive,
)


def create_point(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    lubricant: str,
    kind: str,
    interval_days: int,
    asset_code: str = "",
    dose_ml: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one lubrication point with its interval and dose."""
    cleaned = clean_code(code, "lube point code")
    chosen = specs.check_member(kind, specs.LUBE_KINDS, "lubricant kind")
    require_positive(interval_days, "interval days")
    if dose_ml < 0:
        raise ValidationError("dose must not be negative")
    store.insert_audited(
        actor,
        "lube_point",
        cleaned,
        f"lubricant={lubricant.strip()} interval_days={interval_days}",
        "lube_points",
        {
            "code": cleaned,
            "name": clean_text(name, "point name"),
            "asset_code": asset_code.strip(),
            "lubricant": clean_text(lubricant, "lubricant"),
            "kind": chosen,
            "interval_days": interval_days,
            "dose_ml": dose_ml,
            "status": "active",
            "notes": notes.strip(),
        },
        "lube point",
    )
    return get_point(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "lube_completions", "point_id", "completions", "done_on, code")
    for row in rows:
        done = row["completions"]
        latest = done[-1] if done else None
        row["completion_count"] = len(done)
        row["last_done_on"] = latest["done_on"] if latest else None
        row["latest_condition"] = latest["condition"] if latest else None
        row["next_due_on"] = (
            due_after(str(latest["done_on"]), int(row["interval_days"])) if latest else None
        )
        row["total_ml"] = sum(int(entry["quantity_ml"]) for entry in done)
    return rows


def get_point(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM lube_points WHERE code = ?", code, "lube point", "lube point code"
    )
    return _decorate(store, [row])[0]


def list_points(
    store: Store,
    asset_code: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM lube_points",
        [
            ("asset_code = ?", asset_code.strip() if asset_code else None),
            specs.member_filter("status = ?", status, specs.LUBE_POINT_STATUSES, "status"),
        ],
        "asset_code, code",
    )
    return _decorate(store, rows)


# Active, paused, retired; retired is terminal.
set_point_status = transitions.status_setter(
    "lube_point", "lube_points", "lube point", get_point,
    specs.LUBE_POINT_STATUSES, final=("retired",),
    final_suffix="; status is final", action="lube_point_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def complete_point(
    store: Store,
    actor: str | None,
    code: str,
    point_code: str,
    quantity_ml: int = 0,
    condition: str = "ok",
    done_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record one visit; quantity defaults to the point's dose."""
    cleaned = clean_code(code, "completion code")
    point = get_point(store, point_code)
    if point["status"] == "retired":
        raise ConflictError(f"lube point {point['code']} is retired; visits closed")
    chosen = specs.check_member(condition, specs.LUBE_CONDITIONS, "condition")
    if quantity_ml < 0:
        raise ValidationError("quantity must not be negative")
    used = quantity_ml if quantity_ml else int(point["dose_ml"])
    store.insert_audited(
        actor,
        "lube_completion",
        cleaned,
        f"point={point['code']} condition={chosen} quantity_ml={used}",
        "lube_completions",
        {
            "code": cleaned,
            "point_id": point["id"],
            "done_on": date_or_today(done_on, "done on"),
            "quantity_ml": used,
            "condition": chosen,
            "notes": notes.strip(),
        },
        "lube completion",
    )
    return get_point(store, str(point["code"]))


def lubrication_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Overdue and never-visited points, abnormal findings at the
    last visit, and consumption by lubricant."""
    day = as_of_date(as_of)
    points = [p for p in list_points(store) if p["status"] == "active"]
    overdue = [
        overdue_entry(str(p["code"]), str(p["next_due_on"]), day)
        for p in points
        if p["next_due_on"] is not None and str(p["next_due_on"]) < day.isoformat()
    ]
    abnormal = [
        {"code": p["code"], "asset_code": p["asset_code"], "condition": p["latest_condition"]}
        for p in points
        if p["latest_condition"] in ("contaminated", "dry")
    ]
    by_lubricant: dict[str, int] = {}
    for point in points:
        key = str(point["lubricant"])
        by_lubricant[key] = by_lubricant.get(key, 0) + int(point["total_ml"])
    return {
        "as_of": day.isoformat(),
        "active_points": len(points),
        "overdue": overdue,
        "never_visited": [p["code"] for p in points if p["completion_count"] == 0],
        "abnormal_findings": abnormal,
        "consumption_ml_by_lubricant": [
            {"lubricant": name, "total_ml": total} for name, total in sorted(by_lubricant.items())
        ],
    }
