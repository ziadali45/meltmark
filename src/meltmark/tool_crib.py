"""Tool crib: shared hand tools, gauges and power tools issued
to a person or job and returned in a recorded condition.

An item is available, issued, in repair or retired. Issuing
records who has it and when it is due back; returning records
the condition, and a damaged return sends the item to repair
while a lost return retires it with its replacement cost on
the report. Overdue issues stay visible until returned."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today


def create_item(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str = "hand_tool",
    location: str = "",
    replacement_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one crib item at its home location."""
    cleaned = clean_code(code, "item code")
    if kind not in specs.CRIB_ITEM_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.CRIB_ITEM_KINDS)}")
    if replacement_cents < 0:
        raise ValidationError("replacement cost must not be negative")
    store.insert_audited(
        actor,
        "crib_item",
        cleaned,
        f"name={name.strip()} kind={kind}",
        "crib_items",
        {
            "code": cleaned,
            "name": clean_text(name, "item name"),
            "kind": kind,
            "location": location.strip(),
            "replacement_cents": replacement_cents,
            "status": "available",
            "notes": notes.strip(),
        },
        "crib item",
    )
    return get_item(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "crib_issues", "item_id", "issues", "issued_on, code")
    for row in rows:
        issues = row["issues"]
        open_issues = [i for i in issues if not i["returned_on"]]
        row["issues_count"] = len(issues)
        row["open_issue"] = open_issues[-1] if open_issues else None
        row["last_condition"] = issues[-1]["condition"] if issues else None
    return rows


def get_item(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM crib_items WHERE code = ?", code, "crib item", "item code")
    return _decorate(store, [row])[0]


def list_items(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM crib_items",
        [
            specs.member_filter("kind = ?", kind, specs.CRIB_ITEM_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.CRIB_ITEM_STATUSES, "status"),
        ],
        "kind, name, code",
    )
    return _decorate(store, rows)


# Available, issued, repair, retired; retired is terminal.
set_item_status = transitions.status_setter(
    "crib_item", "crib_items", "crib item", get_item,
    specs.CRIB_ITEM_STATUSES, final=("retired",),
    final_suffix="; status is final", action="crib_item_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def issue_item(
    store: Store,
    actor: str | None,
    code: str,
    item_code: str,
    issued_to: str,
    job_ref: str = "",
    issued_on: str | None = None,
    due_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Issue one available item to a person or job."""
    cleaned = clean_code(code, "issue code")
    item = get_item(store, item_code)
    if item["status"] != "available":
        raise ConflictError(f"item {item['code']} is {item['status']}; cannot issue")
    store.insert_audited(
        actor,
        "crib_issue",
        cleaned,
        f"item={item['code']} to={issued_to.strip()}",
        "crib_issues",
        {
            "code": cleaned,
            "item_id": item["id"],
            "issued_to": clean_text(issued_to, "issued to"),
            "job_ref": job_ref.strip(),
            "issued_on": date_or_today(issued_on, "issued date"),
            "due_on": date_or_today(due_on, "due date") if due_on else None,
            "returned_on": None,
            "condition": None,
            "notes": notes.strip(),
        },
        "crib issue",
    )
    set_item_status(store, actor, str(item["code"]), "issued")
    return get_item(store, str(item["code"]))


def return_item(
    store: Store,
    actor: str | None,
    issue_code: str,
    condition: str = "good",
    returned_on: str | None = None,
) -> dict[str, Any]:
    """Return an issued item in a recorded condition.

    Good or worn returns to available, damaged goes to repair,
    lost retires the item."""
    if condition not in specs.CRIB_CONDITIONS:
        raise ValidationError(f"condition must be one of {', '.join(specs.CRIB_CONDITIONS)}")
    issue = store.by_code(
        "SELECT * FROM crib_issues WHERE code = ?", issue_code, "crib issue", "issue code"
    )
    if issue["returned_on"]:
        raise ConflictError(f"issue {issue['code']} was already returned")
    when = date_or_today(returned_on, "returned date")
    with store.audited(actor, "crib_return", "crib_issue", str(issue["code"])) as entry:
        entry.detail = f"condition={condition}"
        store.conn.execute(
            "UPDATE crib_issues SET returned_on = ?, condition = ? WHERE id = ?",
            (when, condition, issue["id"]),
        )
    rows = store.rows(
        "SELECT i.code FROM crib_items i JOIN crib_issues s ON s.item_id = i.id WHERE s.code = ?",
        (issue["code"],),
    )
    item_code = str(rows[0]["code"])
    next_status = {"good": "available", "worn": "available", "damaged": "repair", "lost": "retired"}
    set_item_status(store, actor, item_code, next_status[condition])
    return get_item(store, item_code)


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Issued, overdue, damaged and lost crib items."""
    day = as_of_date(as_of)
    items = list_items(store)
    overdue = []
    for item in items:
        issue = item["open_issue"]
        if issue and issue["due_on"] and str(issue["due_on"]) < day.isoformat():
            overdue.append(
                {
                    "item_code": item["code"],
                    "issue_code": issue["code"],
                    "issued_to": issue["issued_to"],
                    "due_on": issue["due_on"],
                }
            )
    lost = [i for i in items if i["last_condition"] == "lost"]
    return {
        "as_of": day.isoformat(),
        "items": len(items),
        "available": sum(1 for i in items if i["status"] == "available"),
        "issued": sum(1 for i in items if i["status"] == "issued"),
        "in_repair": [i["code"] for i in items if i["status"] == "repair"],
        "overdue": overdue,
        "lost": [{"code": i["code"], "replacement_cents": i["replacement_cents"]} for i in lost],
        "lost_replacement_cents": sum(int(i["replacement_cents"]) for i in lost),
    }
