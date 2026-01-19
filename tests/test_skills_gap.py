"""Skills coverage: gaps, single points of failure and
certifications expiring inside the horizon."""

from meltmark import skills_gap
from meltmark.store import Store


def _employee(store: Store, code: str, status: str = "active") -> int:
    employee_id = store.conn.execute(
        "INSERT INTO employees (code, name, role, rate_cents_per_minute, "
        "status, created_at) VALUES (?, ?, 'operator', 50, ?, "
        "'2026-01-01T00:00:00+00:00')",
        (code, code, status),
    ).lastrowid
    store.conn.commit()
    return int(employee_id or 0)


def _skill(store: Store, employee_id: int, skill: str, level: int, until: str | None) -> None:
    store.conn.execute(
        "INSERT INTO employee_skills (employee_id, skill, level, "
        "certified_until) VALUES (?, ?, ?, ?)",
        (employee_id, skill, level, until),
    )
    store.conn.commit()


def test_coverage_gap_single_and_covered(store: Store) -> None:
    first = _employee(store, "EMP-1")
    second = _employee(store, "EMP-2")
    _skill(store, first, "pouring", 3, "2027-01-01")
    _skill(store, first, "melting", 2, "2027-01-01")
    _skill(store, second, "melting", 4, "2026-03-01")
    profiles = {p["skill"]: p for p in skills_gap.skill_profiles(store, as_of="2026-01-31")}
    assert profiles["pouring"]["coverage"] == "single_point"
    assert profiles["melting"]["coverage"] == "covered"
    assert profiles["melting"]["max_level"] == 4
    assert profiles["inspection"]["coverage"] == "gap"
    assert profiles["melting"]["expiring_soon"] == ["EMP-2"]


def test_lapsed_and_inactive_do_not_cover(store: Store) -> None:
    first = _employee(store, "EMP-1")
    gone = _employee(store, "EMP-2", status="left")
    _skill(store, first, "pouring", 3, "2025-12-31")
    _skill(store, gone, "melting", 3, "2027-01-01")
    report = skills_gap.report(store, as_of="2026-01-31")
    assert "pouring" in report["gaps"]
    assert "melting" in report["gaps"]


def test_employee_profiles(store: Store) -> None:
    first = _employee(store, "EMP-1")
    second = _employee(store, "EMP-2")
    _skill(store, first, "pouring", 3, "2026-06-01")
    _skill(store, first, "melting", 2, "2026-04-01")
    _skill(store, second, "pouring", 1, None)
    profiles = skills_gap.employee_profiles(store, as_of="2026-01-31")
    assert profiles[0]["employee_code"] == "EMP-1"
    assert profiles[0]["skill_count"] == 2
    assert profiles[0]["next_expiry"] == "2026-04-01"
    assert profiles[1]["next_expiry"] is None
