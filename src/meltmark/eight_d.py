"""8D problem solving: eight disciplines, each owned, dated and
evidenced, from team formation to closure.

Opening a report creates all eight discipline rows pending, so the
checklist exists before anyone asks. Completing a discipline needs
evidence text; closing the report needs every discipline complete.
The report flags overdue disciplines on open reports — the ageing
customers actually chase.
"""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, parse_date


def open_report(
    store: Store,
    actor: str | None,
    code: str,
    title: str,
    customer_code: str = "",
    part_number: str = "",
    opened_on: str | None = None,
    due_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "report code")
    due = parse_date(due_on, "due on").isoformat() if due_on else None
    with store.audited(actor, "open", "eight_d_report", code) as entry:
        entry.detail = title.strip()
        store.insert_unique(
            "INSERT INTO eight_d_reports (code, title, customer_code, part_number, "
            "opened_on, due_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                clean_text(title, "title"),
                customer_code.strip(),
                part_number.strip(),
                date_or_today(opened_on, "opened on"),
                due,
                entry.actor,
                utc_now(),
            ),
            "eight-d report",
            code,
        )
        report = get_report(store, code)
        for discipline in specs.EIGHT_D_DISCIPLINES:
            store.insert_unique(
                "INSERT INTO eight_d_disciplines (code, report_id, discipline, "
                "actor, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    f"{code}-{discipline[:2].upper()}",
                    report["id"],
                    discipline,
                    entry.actor,
                    utc_now(),
                ),
                "eight-d discipline",
                f"{code}-{discipline[:2].upper()}",
            )
    return get_report(store, code)


def get_report(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM eight_d_reports WHERE code = ?",
        code,
        "eight-d report",
        "report code",
    )
    row["disciplines"] = store.rows(
        "SELECT * FROM eight_d_disciplines WHERE report_id = ? ORDER BY discipline",
        (row["id"],),
    )
    row["complete_count"] = sum(1 for item in row["disciplines"] if item["status"] == "complete")
    return row


def assign_discipline(
    store: Store,
    actor: str | None,
    report_code: str,
    discipline: str,
    owner: str,
    due_on: str | None = None,
) -> dict[str, Any]:
    discipline = specs.check_member(discipline, specs.EIGHT_D_DISCIPLINES, "discipline")
    due = parse_date(due_on, "due on").isoformat() if due_on else None
    with store.audited(actor, "assign", "eight_d_report", report_code) as entry:
        report = get_report(store, report_code)
        entry.code = report["code"]
        entry.detail = f"{discipline} -> {owner.strip()}"
        store.conn.execute(
            "UPDATE eight_d_disciplines SET owner = ?, due_on = ? "
            "WHERE report_id = ? AND discipline = ?",
            (clean_text(owner, "owner"), due, report["id"], discipline),
        )
        if report["status"] == "open":
            store.conn.execute(
                "UPDATE eight_d_reports SET status = 'in_progress' WHERE id = ?",
                (report["id"],),
            )
    return get_report(store, report_code)


def complete_discipline(
    store: Store,
    actor: str | None,
    report_code: str,
    discipline: str,
    evidence: str,
    completed_on: str | None = None,
) -> dict[str, Any]:
    discipline = specs.check_member(discipline, specs.EIGHT_D_DISCIPLINES, "discipline")
    if not evidence.strip():
        raise ValidationError("completing a discipline needs evidence")
    with store.audited(actor, "complete", "eight_d_report", report_code) as entry:
        report = get_report(store, report_code)
        entry.code = report["code"]
        entry.detail = discipline
        if report["status"] == "closed":
            raise ConflictError(f"report {report['code']} is closed")
        current = next(item for item in report["disciplines"] if item["discipline"] == discipline)
        if current["status"] == "complete":
            raise ConflictError(f"{discipline} is already complete")
        store.conn.execute(
            "UPDATE eight_d_disciplines SET status = 'complete', evidence = ?, "
            "completed_on = ? WHERE id = ?",
            (
                evidence.strip(),
                date_or_today(completed_on, "completed on"),
                current["id"],
            ),
        )
    return get_report(store, report_code)
