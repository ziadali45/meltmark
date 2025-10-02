"""Tool crib: shared hand tools, gauges and power tools issued
to a person or job and returned in a recorded condition.

An item is available, issued, in repair or retired. Issuing
records who has it and when it is due back; returning records
the condition, and a damaged return sends the item to repair
while a lost return retires it with its replacement cost on
the report. Overdue issues stay visible until returned."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text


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
