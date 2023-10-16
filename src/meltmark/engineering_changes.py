"""Engineering change records and their impact assessments, split
from the revision register in engineering.py. A change moves a part
to a new revision; impacts state what it touches, how stock and
orders are dispositioned, and who owns closing each one."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text


def get_change(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM engineering_changes WHERE code = ?",
        code,
        "engineering change",
        "change code",
    )
    row["allowed_transitions"] = list(specs.CHANGE_TRANSITIONS[row["status"]])
    row["impacts"] = store.rows(
        "SELECT * FROM change_impacts WHERE change_id = ? ORDER BY area, code", (row["id"],)
    )
    return row


def list_changes(
    store: Store, status: str | None = None, part_number: str | None = None
) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT * FROM engineering_changes",
        [
            specs.member_filter("status = ?", status, specs.CHANGE_STATUSES, "status"),
            ("part_number = ?", part_number.strip() if part_number else None),
        ],
        "created_at, code",
    )
    for row in rows:
        row["allowed_transitions"] = list(specs.CHANGE_TRANSITIONS[row["status"]])
    return rows


def add_impact(
    store: Store,
    actor: str | None,
    code: str,
    change_code: str,
    area: str,
    detail: str,
    disposition: str = "none",
    owner: str = "",
) -> dict[str, Any]:
    """Record one assessed impact of a change: what it touches, how
    existing stock/orders are dispositioned, and who owns closing it.
    Impacts may be added until the change is decided."""
    code = clean_code(code, "impact code")
    area = specs.check_member(area, specs.IMPACT_AREAS, "impact area")
    disposition = specs.check_member(disposition, specs.IMPACT_DISPOSITIONS, "disposition")
    detail = clean_text(detail, "impact detail")
    with store.audited(actor, "add_impact", "engineering_change", change_code) as entry:
        change = get_change(store, change_code)
        if change["status"] in ("rejected", "implemented", "cancelled"):
            raise ConflictError(f"change {change['code']} is {change['status']}; impacts closed")
        entry.code = change["code"]
        entry.detail = f"{area}: {disposition}"
        store.insert_unique(
            "INSERT INTO change_impacts (code, change_id, area, detail, disposition, "
            "owner, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (code, change["id"], area, detail, disposition, owner.strip(), entry.actor, utc_now()),
            "change impact",
            code,
        )
    return get_impact(store, code)


def get_impact(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT i.*, c.code AS change_code FROM change_impacts i "
        "JOIN engineering_changes c ON c.id = i.change_id WHERE i.code = ?",
        code,
        "change impact",
        "impact code",
    )


def complete_impact(
    store: Store, actor: str | None, code: str, completed_by: str = ""
) -> dict[str, Any]:
    with store.audited(actor, "complete_impact", "change_impact", code) as entry:
        impact = get_impact(store, code)
        if impact["status"] == "done":
            raise ConflictError(f"impact {impact['code']} is already done")
        entry.code = impact["code"]
        entry.detail = f"{impact['area']} disposition={impact['disposition']}"
        store.conn.execute(
            "UPDATE change_impacts SET status = 'done', completed_by = ?, "
            "completed_at = ? WHERE id = ?",
            (completed_by.strip() or entry.actor, utc_now(), impact["id"]),
        )
    return get_impact(store, code)
