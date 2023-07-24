"""Depth checks: ageing, expiry windows and repeat-failure logic in
the quality reports, exercised at their boundaries."""

from meltmark import complaints, internal_audit, lpa, ppap, warehouse
from meltmark.store import Store
from seed import ACTOR


def test_warehouse_ageing_buckets(foundry: Store) -> None:
    warehouse.create_bin(foundry, ACTOR, "BIN-1", capacity_units=100, zone="A")
    warehouse.putaway(
        foundry, ACTOR, "STK-OLD", "PH-100", 5, "BIN-1",
        received_on="2026-01-01",
    )  # fmt: skip
    warehouse.putaway(
        foundry, ACTOR, "STK-NEW", "PH-100", 7, "BIN-1",
        received_on="2026-12-20",
    )  # fmt: skip
    ageing = warehouse.stock_ageing(foundry, "2026-12-25")
    total = sum(bucket["units"] for bucket in ageing["buckets"].values())
    assert total == 12
    assert ageing["oldest"][0]["code"] == "STK-OLD"
    assert ageing["oldest"][0]["age_days"] >= 350


def test_ppap_interim_boundary(foundry: Store) -> None:
    ppap.create_submission(foundry, ACTOR, "PPAP-1", "PH-100", "ACME", level=1)
    ppap.record_element(
        foundry, ACTOR, "E-1", "PPAP-1", "part_submission_warrant",
        reference="PSW-1",
    )  # fmt: skip
    ppap.submit(foundry, ACTOR, "PPAP-1", "2026-12-01")
    ppap.disposition(
        foundry, ACTOR, "PPAP-1", "interim", "sqe",
        disposition_on="2026-12-02", interim_until="2026-12-25",
    )  # fmt: skip
    on_day = ppap.ppap_report(foundry, "2026-12-25")
    assert on_day["interim_expired"] == []
    assert on_day["interim_expiring_soon"] == ["PPAP-1"]
    after = ppap.ppap_report(foundry, "2026-12-26")
    assert after["interim_expired"] == ["PPAP-1"]


def test_complaint_close_average(foundry: Store) -> None:
    complaints.raise_complaint(foundry, ACTOR, "CC-1", "ACME", "porosity", received_on="2026-12-01")
    for step in (
        "containment",
        "root_cause",
        "corrective_action",
        "verification",
    ):
        complaints.advance_complaint(foundry, ACTOR, "CC-1", step, "evidence")
    complaints.advance_complaint(
        foundry, ACTOR, "CC-1", "closed", "accepted", closed_on="2026-12-11"
    )
    report = complaints.complaint_report(foundry, "2026-12-25")
    assert report["average_days_to_close"] == 10.0
    assert report["open_by_status"]["open"] == 0


def test_lpa_repeat_failures(foundry: Store) -> None:
    for code, layer in (("LPA-1", "operator"), ("LPA-2", "manager")):
        lpa.record_check(
            foundry, ACTOR, code, layer, "melting", "lee",
            checked_on="2026-12-24",
        )  # fmt: skip
        lpa.record_item(
            foundry, ACTOR, f"I-{code}", code, "charge dried?",
            "nonconforming", correction="dried and rechecked",
        )  # fmt: skip
    report = lpa.lpa_report(foundry, "2026-12-25")
    assert report["repeat_failures"] == ["charge dried?"]
    assert report["conformance_bp"] == 0


def test_audit_coverage_year(foundry: Store) -> None:
    internal_audit.schedule_audit(
        foundry, ACTOR, "IA-1", "warehouse", "Stores", "lee", "2026-12-20"
    )
    internal_audit.add_finding(foundry, ACTOR, "F-1", "IA-1", "positive", "labelling exemplary")
    internal_audit.complete_audit(foundry, ACTOR, "IA-1", "2026-12-21")
    report = internal_audit.audit_report(foundry, "2026-12-25")
    assert report["areas_covered_this_year"] == ["warehouse"]
    next_year = internal_audit.audit_report(foundry, "2027-01-05")
    assert next_year["areas_covered_this_year"] == []
