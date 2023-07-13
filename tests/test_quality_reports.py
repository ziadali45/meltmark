"""Report shapes across the quality modules: empty databases report
honestly, and seeded data lands in the right buckets."""

from meltmark import (
    calibration,
    complaints,
    documents,
    engineering,
    environment,
    fmea,
    internal_audit,
    lpa,
    msa,
    packaging,
    ppap,
    quality_review,
    recall,
    supplier_quality,
    training,
    warehouse,
)
from meltmark.store import Store
from seed import ACTOR


def test_empty_reports(foundry: Store) -> None:
    assert calibration.calibration_report(foundry)["instruments_total"] == 0
    assert documents.document_report(foundry)["documents_total"] == 0
    assert engineering.engineering_report(foundry)["open_changes"] == []
    assert warehouse.warehouse_report(foundry)["bins_total"] == 0
    assert fmea.fmea_report(foundry)["studies"] == 0
    assert recall.recall_report(foundry)["drills_total"] == 0
    assert packaging.packaging_report(foundry)["units_total"] == 0
    assert internal_audit.audit_report(foundry)["audits_total"] == 0
    assert msa.msa_report(foundry)["studies_total"] == 0
    assert ppap.ppap_report(foundry)["submissions_total"] == 0
    assert complaints.complaint_report(foundry)["complaints_total"] == 0
    assert lpa.lpa_report(foundry)["checks_total"] == 0
    assert supplier_quality.supplier_quality_report(foundry)["approved"] == []
    assert training.competency_matrix(foundry)["operations"] == []
    env = environment.environmental_report(foundry, "2026-12-01", "2026-12-31")
    assert env["total_waste_g"] == 0


def test_review_signal_shape(foundry: Store) -> None:
    review = quality_review.management_review(foundry, "2026-12-25")
    for signal in review["signals"]:
        assert set(signal) == {"area", "signal", "count", "items"}
        assert signal["count"] == len(signal["items"])
    assert review["signal_total"] == sum(signal["count"] for signal in review["signals"])
    assert review["active_signals"] == [signal for signal in review["signals"] if signal["count"]]


def test_seeded_buckets(foundry: Store) -> None:
    warehouse.create_bin(foundry, ACTOR, "BIN-1", capacity_units=10, zone="A")
    warehouse.putaway(foundry, ACTOR, "STK-1", "PH-100", 10, "BIN-1")
    report = warehouse.warehouse_report(foundry, "2026-12-25")
    assert report["available_units"] == 10
    assert report["bins_near_full"] == ["BIN-1"]
    packaging.create_pack_spec(foundry, ACTOR, "PS-1", "PH-100", "crate", 10)
    packaging.pack_unit(foundry, ACTOR, "PU-1", "PS-1", 10, "LBL-1")
    pack = packaging.packaging_report(foundry)
    assert pack["units_by_status"]["open"] == 1
    assert pack["unsealed"] == ["PU-1"]
