"""Training analytics: pass rate, expired certifications
and upcoming expiries."""

from meltmark import training_analytics
from meltmark.store import Store


def _seed(store: Store) -> None:
    store.conn.execute(
        "INSERT INTO employees (code, name, role, rate_cents_per_minute, "
        "created_at) VALUES ('EMP-1', 'Ada', 'operator', 100, "
        "'2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO training_courses (code, title, skill, validity_days, "
        "actor, created_at) VALUES ('CRS-1', 'Forklift', 'maintenance', 365, "
        "'test', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO training_records (code, employee_id, course_id, "
        "completed_on, expires_on, result, score_bp, actor, created_at) "
        "VALUES ('TRN-1', 1, 1, '2025-02-01', '2026-02-01', 'pass', 9000, "
        "'test', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO training_records (code, employee_id, course_id, "
        "completed_on, expires_on, result, score_bp, actor, created_at) "
        "VALUES ('TRN-2', 1, 1, '2026-01-01', '2027-01-01', 'fail', 4000, "
        "'test', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.commit()


def test_expiring_and_pass_rate(store: Store) -> None:
    _seed(store)
    report = training_analytics.report(store, as_of="2026-01-31")
    assert report["records"] == 2
    assert report["pass_bp"] == 5000
    assert report["expired"] == 0
    assert report["expiring_90d"][0]["code"] == "TRN-1"
    assert report["expiring_90d"][0]["days_remaining"] == 1


def test_course_profiles(store: Store) -> None:
    _seed(store)
    profiles = training_analytics.course_profiles(store, as_of="2026-03-01")
    assert profiles[0]["title"] == "Forklift"
    assert profiles[0]["expired"] == 1
    assert profiles[0]["mean_score_bp"] == 6500
