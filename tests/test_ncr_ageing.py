"""NCR ageing report: open buckets by age and severity, mean
closure days by disposition."""

from meltmark import ncr_ageing
from meltmark.store import Store
from seed import raw_customer


def _ncr(
    store: Store,
    code: str,
    severity: str,
    status: str,
    created_at: str,
    disposition: str | None = None,
    closed_at: str | None = None,
) -> None:
    store.conn.execute(
        "INSERT INTO nonconformances (code, lot_id, reason_code, severity, "
        "status, disposition, description, created_at, closed_at) VALUES "
        "(?, 1, 'porosity', ?, ?, ?, 'found at inspection', ?, ?)",
        (code, severity, status, disposition, created_at, closed_at),
    )


def test_ageing_buckets_and_closure(store: Store) -> None:
    raw_customer(store)
    _ncr(store, "NCR-1", "major", "open", "2027-01-30T00:00:00+00:00")
    _ncr(store, "NCR-2", "minor", "open", "2027-01-20T00:00:00+00:00")
    _ncr(store, "NCR-3", "major", "open", "2026-12-15T00:00:00+00:00")
    _ncr(store, "NCR-4", "critical", "open", "2026-10-01T00:00:00+00:00")
    _ncr(
        store,
        "NCR-5",
        "minor",
        "closed",
        "2027-01-01T00:00:00+00:00",
        "rework",
        "2027-01-11T00:00:00+00:00",
    )
    _ncr(
        store,
        "NCR-6",
        "major",
        "closed",
        "2027-01-01T00:00:00+00:00",
        "scrap",
        "2027-01-21T00:00:00+00:00",
    )
    store.conn.commit()
    report = ncr_ageing.ncr_ageing(store, as_of="2027-02-01")
    assert report["open"] == 4
    assert report["buckets"] == {
        "0-7 days": 1,
        "8-30 days": 1,
        "31-90 days": 1,
        "over 90 days": 1,
    }
    assert report["open_by_severity"] == {"major": 2, "minor": 1, "critical": 1}
    assert report["oldest_open"][0]["code"] == "NCR-4"
    assert report["oldest_open"][0]["age_days"] == 123
    closure = {row["disposition"]: row for row in report["closure_by_disposition"]}
    assert closure["rework"]["closed"] == 1
    assert closure["rework"]["mean_days"] == 10.0
    assert closure["scrap"]["mean_days"] == 20.0


def test_empty_store(store: Store) -> None:
    report = ncr_ageing.ncr_ageing(store, as_of="2027-02-01")
    assert report["open"] == 0
    assert report["oldest_open"] == []
    assert report["closure_by_disposition"] == []
