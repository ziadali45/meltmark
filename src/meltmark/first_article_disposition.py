"""First-article disposition and coverage report."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.first_article import get_fai
from meltmark.store import Store
from meltmark.units import clean_text, date_or_today


def dispose_fai(
    store: Store,
    actor: str | None,
    code: str,
    disposition: str,
    disposition_by: str,
    disposition_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    wanted = specs.check_member(disposition, specs.FAI_DISPOSITIONS, "disposition")
    if wanted == "open":
        raise ValidationError("disposition must close the inspection")
    with store.audited(actor, "dispose", "first_article_inspection", code) as entry:
        fai = get_fai(store, code)
        entry.code = fai["code"]
        entry.detail = wanted
        if fai["disposition"] != "open":
            raise ConflictError(f"fai {fai['code']} is already {fai['disposition']}")
        if not fai["dimensions"]:
            raise ValidationError("an fai with no dimensions cannot be disposed")
        if fai["pending_count"]:
            raise ValidationError(f"{fai['pending_count']} dimension(s) still unmeasured")
        if wanted == "accepted" and fai["failed_count"]:
            raise ValidationError("failed dimensions block acceptance")
        if wanted == "conditional" and not notes.strip():
            raise ValidationError("conditional acceptance needs deviation notes")
        store.conn.execute(
            "UPDATE first_article_inspections SET disposition = ?, "
            "disposition_by = ?, disposition_on = ?, "
            "notes = CASE WHEN ? != '' THEN ? ELSE notes END WHERE id = ?",
            (
                wanted,
                clean_text(disposition_by, "disposition by"),
                date_or_today(disposition_on, "disposition on"),
                notes.strip(),
                notes.strip(),
                fai["id"],
            ),
        )
    return get_fai(store, code)


def fai_report(store: Store) -> dict[str, Any]:
    """Open inspections with pending/failed counts; parts under order
    with no accepted FAI named."""
    rows = store.rows(
        "SELECT code, part_number, disposition FROM first_article_inspections ORDER BY code"
    )
    open_rows = []
    for row in rows:
        if row["disposition"] == "open":
            detail = get_fai(store, str(row["code"]))
            open_rows.append(
                {
                    "code": row["code"],
                    "part_number": row["part_number"],
                    "pending_count": detail["pending_count"],
                    "failed_count": detail["failed_count"],
                }
            )
    accepted_parts = {str(row["part_number"]) for row in rows if row["disposition"] == "accepted"}
    ordered = store.rows(
        "SELECT DISTINCT part_number FROM orders "
        "WHERE status IN ('confirmed', 'in_production') ORDER BY part_number"
    )
    return {
        "total": len(rows),
        "open": open_rows,
        "ordered_parts_without_accepted_fai": [
            row["part_number"] for row in ordered if str(row["part_number"]) not in accepted_parts
        ],
    }
