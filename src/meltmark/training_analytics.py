"""Training-expiry analytics: certifications lapsing by
course and employee, pass rates and score spread.

An expired certificate for a safety-critical skill is a
staffing constraint, not paperwork, so expiries are named
with days remaining rather than counted in aggregate."""

from typing import Any

from meltmark.store import Store
from meltmark.units import as_of_date, parse_date


def record_rows(store: Store) -> list[dict[str, Any]]:
    """Every training record with course and employee."""
    rows = store.rows(
        "SELECT r.code, e.code AS employee_code, c.title, c.skill, "
        "r.completed_on, r.expires_on, r.result, r.score_bp "
        "FROM training_records r "
        "JOIN employees e ON e.id = r.employee_id "
        "JOIN training_courses c ON c.id = r.course_id "
        "ORDER BY r.completed_on, r.code"
    )
    for row in rows:
        row["expiry_day"] = (
            parse_date(str(row["expires_on"])[:10], "expiry date") if row["expires_on"] else None
        )
    return rows


def course_profiles(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    """Pass rate, scores and expiries per course."""
    day = as_of_date(as_of)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in record_rows(store):
        grouped.setdefault(str(row["title"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for title, rows in grouped.items():
        scores = [int(row["score_bp"]) for row in rows if row["score_bp"] is not None]
        profiles.append(
            {
                "title": title,
                "skill": rows[0]["skill"],
                "records": len(rows),
                "passed": sum(1 for row in rows if row["result"] == "pass"),
                "mean_score_bp": sum(scores) // len(scores) if scores else None,
                "expired": sum(
                    1 for row in rows if row["expiry_day"] is not None and row["expiry_day"] < day
                ),
            }
        )
    profiles.sort(key=lambda p: (-int(p["expired"]), str(p["title"])))
    return profiles


def expiring(store: Store, as_of: str | None = None, within_days: int = 90) -> list[dict[str, Any]]:
    """Certifications expired or expiring within the
    window, soonest first."""
    day = as_of_date(as_of)
    entries: list[dict[str, Any]] = []
    for row in record_rows(store):
        if row["expiry_day"] is None or row["result"] != "pass":
            continue
        remaining = (row["expiry_day"] - day).days
        if remaining <= within_days:
            entries.append(
                {
                    "code": row["code"],
                    "employee_code": row["employee_code"],
                    "title": row["title"],
                    "skill": row["skill"],
                    "days_remaining": remaining,
                }
            )
    entries.sort(key=lambda e: (int(e["days_remaining"]), str(e["code"])))
    return entries


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Training picture: pass rate, expired certifications
    and the next ninety days of expiries."""
    rows = record_rows(store)
    passed = [row for row in rows if row["result"] == "pass"]
    soon = expiring(store, as_of=as_of)
    return {
        "records": len(rows),
        "passed": len(passed),
        "pass_bp": len(passed) * 10_000 // len(rows) if rows else 0,
        "expired": sum(1 for entry in soon if int(entry["days_remaining"]) < 0),
        "expiring_90d": soon,
        "courses": course_profiles(store, as_of=as_of),
    }
