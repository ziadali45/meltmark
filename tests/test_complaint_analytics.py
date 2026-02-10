"""Complaint analytics: severity ageing, overdue response
dates, closure speed and repeat customers."""

from meltmark import complaint_analytics
from meltmark.store import Store


def _complaint(
    store: Store,
    code: str,
    customer: str,
    severity: str,
    status: str,
    received: str,
    due: str | None = None,
    closed: str | None = None,
) -> None:
    store.conn.execute(
        "INSERT INTO customer_complaints (code, customer_code, part_number, "
        "source, severity, title, quantity, received_on, response_due_on, "
        "status, closed_on, actor, created_at) VALUES "
        "(?, ?, 'P-1', 'customer', ?, 'issue', 5, ?, ?, ?, ?, 'test', "
        "'2026-01-01T00:00:00+00:00')",
        (code, customer, severity, received, due, status, closed),
    )
    store.conn.commit()


def test_severity_profiles_and_overdue(store: Store) -> None:
    _complaint(store, "CMP-1", "CUST-1", "critical", "containment", "2026-01-01", due="2026-01-10")
    _complaint(store, "CMP-2", "CUST-1", "minor", "closed", "2026-01-01", closed="2026-01-21")
    profiles = {
        p["severity"]: p for p in complaint_analytics.severity_profiles(store, as_of="2026-01-31")
    }
    assert profiles["critical"]["overdue"] == 1
    assert profiles["critical"]["oldest_open_days"] == 30
    assert profiles["minor"]["mean_closure_days"] == 20


def test_report_repeat_customers(store: Store) -> None:
    for index in range(3):
        _complaint(store, f"CMP-{index}", "CUST-1", "major", "open", "2026-01-15")
    _complaint(store, "CMP-9", "CUST-2", "critical", "open", "2026-01-20", due="2026-01-25")
    report = complaint_analytics.report(store, as_of="2026-01-31")
    assert report["complaints"] == 4
    assert report["open"] == 4
    assert report["critical_open"] == 1
    assert report["overdue_codes"] == ["CMP-9"]
    assert report["repeat_customers"] == ["CUST-1"]


def test_source_and_customer_profiles(store: Store) -> None:
    _complaint(store, "CMP-1", "CUST-1", "major", "open", "2026-01-15")
    sources = complaint_analytics.source_profiles(store)
    assert sources[0]["source"] == "customer"
    assert sources[0]["quantity"] == 5
    customers = complaint_analytics.customer_profiles(store, as_of="2026-01-31")
    assert customers[0]["parts"] == ["P-1"]
