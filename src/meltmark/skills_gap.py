"""Skills coverage analytics: which foundry skills rest on
one person's shoulders, whose certification lapses next,
and where the bench is deep enough to cover absence.

A skill is covered when an active employee holds it with a
certification still in date. One holder is a single point
of failure; none is a gap the roster cannot fill at all."""

from typing import Any

from meltmark import specs
from meltmark.store import Store
from meltmark.units import as_of_date, parse_date

EXPIRY_HORIZON_DAYS = 90


def skill_rows(store: Store) -> list[dict[str, Any]]:
    """Employee skill holdings with employee status."""
    return store.rows(
        "SELECT e.code AS employee_code, e.name, e.role, e.status, "
        "s.skill, s.level, s.certified_until "
        "FROM employee_skills s JOIN employees e ON e.id = s.employee_id "
        "ORDER BY s.skill, e.code"
    )


def _certified(row: dict[str, Any], day: Any) -> bool:
    if row["status"] != "active":
        return False
    if not row["certified_until"]:
        return True
    return bool(parse_date(str(row["certified_until"])[:10], "certified date") >= day)


def skill_profiles(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    """Coverage profile per skill, thinnest bench first."""
    day = as_of_date(as_of)
    rows = skill_rows(store)
    profiles: list[dict[str, Any]] = []
    for skill in specs.SKILLS:
        group = [row for row in rows if row["skill"] == skill]
        holders = [row for row in group if _certified(row, day)]
        expiring = [
            row
            for row in holders
            if row["certified_until"]
            and 0
            <= (parse_date(str(row["certified_until"])[:10], "certified date") - day).days
            <= EXPIRY_HORIZON_DAYS
        ]
        profiles.append(
            {
                "skill": skill,
                "holders": len(holders),
                "holder_codes": [row["employee_code"] for row in holders],
                "max_level": max((int(r["level"]) for r in holders), default=None),
                "expiring_soon": [row["employee_code"] for row in expiring],
                "lapsed": len(group) - len(holders),
                "coverage": (
                    "gap" if not holders else "single_point" if len(holders) == 1 else "covered"
                ),
            }
        )
    profiles.sort(key=lambda p: (int(p["holders"]), str(p["skill"])))
    return profiles


def employee_profiles(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    """Certified skills per active employee, most versatile
    first, with the next certification to lapse."""
    day = as_of_date(as_of)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in skill_rows(store):
        if row["status"] == "active":
            grouped.setdefault(str(row["employee_code"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for employee, rows in grouped.items():
        certified = [row for row in rows if _certified(row, day)]
        expiries = sorted(
            str(row["certified_until"]) for row in certified if row["certified_until"]
        )
        profiles.append(
            {
                "employee_code": employee,
                "name": rows[0]["name"],
                "role": rows[0]["role"],
                "certified_skills": sorted(str(r["skill"]) for r in certified),
                "skill_count": len(certified),
                "next_expiry": expiries[0] if expiries else None,
            }
        )
    profiles.sort(key=lambda p: (-int(p["skill_count"]), str(p["employee_code"])))
    return profiles


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Skills picture: gaps, single points of failure,
    certifications expiring inside the horizon and the
    deepest bench."""
    profiles = skill_profiles(store, as_of=as_of)
    employees = employee_profiles(store, as_of=as_of)
    return {
        "skills": len(profiles),
        "employees_with_skills": len(employees),
        "gaps": [p["skill"] for p in profiles if p["coverage"] == "gap"],
        "single_points": [p["skill"] for p in profiles if p["coverage"] == "single_point"],
        "expiring_soon": [
            {"skill": p["skill"], "employees": p["expiring_soon"]}
            for p in profiles
            if p["expiring_soon"]
        ],
        "thinnest": profiles[:3],
        "most_versatile": employees[:3],
    }
