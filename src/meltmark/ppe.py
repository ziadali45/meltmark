"""Personal protective equipment: helmets, gloves, aprons
and boots issued per person, with replacement falling due
by age since issue and condition on return."""

from typing import Any

from meltmark import entities, specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    date_or_today,
    parse_date,
    require_positive,
)


def create_item(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    replacement_days: int,
    size: str = "",
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one PPE item into stock."""
    cleaned = clean_code(code, "ppe code")
    checked = specs.check_member(kind, specs.PPE_KINDS, "ppe kind")
    store.insert_audited(
        actor,
        "ppe_item",
        cleaned,
        f"kind={checked} size={size.strip()}",
        "ppe_items",
        {
            "code": cleaned,
            "kind": checked,
            "size": size.strip(),
            "replacement_days": require_positive(replacement_days, "replacement days"),
            "cost_cents": cost_cents,
            "status": "in_stock",
            "notes": notes.strip(),
        },
        "ppe item",
    )
    return get_item(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "ppe_issues", "item_id", "issues", "issued_on, code")
    day = as_of_date(None)
    for row in rows:
        open_issues = [issue for issue in row["issues"] if not issue["returned_on"]]
        row["issues_count"] = len(row["issues"])
        row["open_issue"] = open_issues[-1] if open_issues else None
        row["holder"] = open_issues[-1]["employee_code"] if open_issues else None
        if open_issues:
            issued = parse_date(str(open_issues[-1]["issued_on"]), "issued date")
            row["days_issued"] = (day - issued).days
            row["replacement_due"] = row["days_issued"] >= int(row["replacement_days"])
        else:
            row["days_issued"] = None
            row["replacement_due"] = False
    return rows


get_item = entities.code_getter("ppe_items", "ppe item", _decorate)
list_items = entities.status_lister("ppe_items", specs.PPE_STATUSES, _decorate, "code")


def issue_item(
    store: Store,
    actor: str | None,
    code: str,
    item_code: str,
    employee_code: str,
    issued_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Issue a stocked item to a person."""
    cleaned = clean_code(code, "ppe issue code")
    item = get_item(store, item_code)
    if item["status"] != "in_stock":
        raise ValidationError(f"ppe item {item['code']} is {item['status']}, not in stock")
    store.insert_audited(
        actor,
        "ppe_issue",
        cleaned,
        f"item={item['code']} employee={employee_code.strip()}",
        "ppe_issues",
        {
            "code": cleaned,
            "item_id": item["id"],
            "employee_code": clean_text(employee_code, "employee code"),
            "issued_on": date_or_today(issued_on, "issued date"),
            "returned_on": None,
            "condition": "good",
            "notes": notes.strip(),
        },
        "ppe issue",
    )
    with store.audited(actor, "ppe_status", "ppe_item", str(item["code"])) as entry:
        entry.detail = "in_stock->issued"
        store.conn.execute("UPDATE ppe_items SET status = 'issued' WHERE id = ?", (item["id"],))
    return get_item(store, str(item["code"]))


def return_item(
    store: Store,
    actor: str | None,
    code: str,
    condition: str = "good",
    returned_on: str | None = None,
) -> dict[str, Any]:
    """Return an issued item; damaged or lost kit retires
    instead of returning to stock."""
    cleaned = clean_code(code, "ppe code")
    checked = specs.check_member(condition, specs.PPE_CONDITIONS, "ppe condition")
    item = get_item(store, cleaned)
    if item["status"] != "issued" or not item["open_issue"]:
        raise ValidationError(f"ppe item {item['code']} is not issued")
    day = date_or_today(returned_on, "returned date")
    target = "retired" if checked in ("damaged", "lost") else "in_stock"
    with store.audited(actor, "ppe_return", "ppe_item", cleaned) as entry:
        entry.code = item["code"]
        entry.detail = f"condition={checked} issued->{target}"
        store.conn.execute(
            "UPDATE ppe_issues SET returned_on = ?, condition = ? WHERE id = ?",
            (day, checked, item["open_issue"]["id"]),
        )
        store.conn.execute("UPDATE ppe_items SET status = ? WHERE id = ?", (target, item["id"]))
    return get_item(store, cleaned)


def report(store: Store) -> dict[str, Any]:
    """PPE picture: census by status and kind, stock gaps by
    kind, replacement-due kit and who holds it."""
    items = list_items(store)
    by_status = {
        status: sum(1 for item in items if item["status"] == status)
        for status in specs.PPE_STATUSES
    }
    by_kind: dict[str, dict[str, Any]] = {}
    for kind in specs.PPE_KINDS:
        group = [item for item in items if item["kind"] == kind]
        by_kind[kind] = {
            "items": len(group),
            "in_stock": sum(1 for item in group if item["status"] == "in_stock"),
            "issued": sum(1 for item in group if item["status"] == "issued"),
        }
    due = [item for item in items if item["replacement_due"]]
    return {
        "items": len(items),
        "by_status": by_status,
        "by_kind": by_kind,
        "kinds_out_of_stock": [
            kind for kind, profile in by_kind.items() if profile["in_stock"] == 0
        ],
        "replacement_due": [
            {"code": item["code"], "kind": item["kind"], "holder": item["holder"]} for item in due
        ],
        "stock_value_cents": sum(
            int(item["cost_cents"]) for item in items if item["status"] == "in_stock"
        ),
    }
