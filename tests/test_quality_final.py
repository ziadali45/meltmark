"""Round-close checks: bundle version, command surface and the
management review agree with each other."""

from meltmark import quality_review
from meltmark.exporting import BUNDLE_VERSION, export_bundle
from meltmark.store import Store


def test_bundle_carries_quality_sections(foundry: Store) -> None:
    bundle = export_bundle(foundry)
    assert bundle["version"] == BUNDLE_VERSION == 7
    for section in (
        "part_revisions",
        "finished_stock",
        "instruments",
        "supplier_approvals",
        "training_records",
        "controlled_documents",
        "waste_records",
        "recall_drills",
        "fmea_studies",
        "packed_units",
        "internal_audits",
        "msa_studies",
        "ppap_submissions",
        "customer_complaints",
        "lpa_checks",
    ):
        assert section in bundle, section
        assert bundle[section] == []


def test_review_sources_match_signals(foundry: Store) -> None:
    review = quality_review.management_review(foundry, "2026-12-25")
    areas = {signal["area"] for signal in review["signals"]}
    assert areas == {
        "calibration",
        "training",
        "documents",
        "supplier_quality",
        "engineering",
        "warehouse",
        "fmea",
        "recall",
        "packaging",
        "environment",
        "internal_audit",
        "msa",
        "ppap",
        "complaints",
        "lpa",
    }
    assert len(review["sources"]) == len(areas)


def test_audit_trail_stays_local(foundry: Store) -> None:
    bundle = export_bundle(foundry)
    assert "audit_log" not in bundle
    assert "audit_entries" not in bundle
    assert bundle["alloys"]
    assert bundle["orders"]
