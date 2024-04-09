"""8D closure rule and ageing report."""

from typing import Any

from meltmark.eight_d import get_report
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from meltmark.units import as_of_date, date_or_today, parse_date


def close_report(
    store: Store, actor: str | None, code: str, closed_on: str | None = None
) -> dict[str, Any]:
    with store.audited(actor, "close", "eight_d_report", code) as entry:
        report = get_report(store, code)
        entry.code = report["code"]
        if report["status"] == "closed":
            raise ConflictError(f"report {report['code']} is already closed")
        pending = [
            item["discipline"] for item in report["disciplines"] if item["status"] != "complete"
        ]
        if pending:
            raise ValidationError(f"disciplines incomplete: {', '.join(pending)}")
        store.conn.execute(
            "UPDATE eight_d_reports SET status = 'closed', closed_on = ? WHERE id = ?",
            (date_or_today(closed_on, "closed on"), report["id"]),
        )
    return get_report(store, code)


def eight_d_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Open reports with ageing and overdue disciplines."""
    day = as_of_date(as_of)
    rows = store.rows("SELECT * FROM eight_d_reports ORDER BY opened_on, code")
    open_rows = []
    overdue: list[str] = []
    for row in rows:
        if row["status"] == "closed":
            continue
        detail = get_report(store, str(row["code"]))
        opened = parse_date(row["opened_on"], "opened on")
        late = [
            f"{row['code']}:{item['discipline']}"
            for item in detail["disciplines"]
            if item["status"] != "complete"
            and item["due_on"]
            and parse_date(item["due_on"], "due on") < day
        ]
        overdue.extend(late)
        open_rows.append(
            {
                "code": row["code"],
                "title": row["title"],
                "status": row["status"],
                "age_days": (day - opened).days,
                "complete_count": detail["complete_count"],
                "overdue_disciplines": late,
            }
        )
    return {
        "as_of": day.isoformat(),
        "total": len(rows),
        "open": open_rows,
        "overdue_disciplines": overdue,
    }
