"""Management review: signals aggregate the quality-system reports."""

from meltmark import calibration, documents, quality_review
from meltmark.store import Store
from seed import ACTOR


def test_management_review_signals(foundry: Store) -> None:
    calibration.register_instrument(
        foundry, ACTOR, "PYR-1", "Pyrometer", "pyrometer", 5000, 90, unit="C"
    )
    documents.create_document(
        foundry, ACTOR, "WI-1", "WI-GRIND", "A", "Grinding", "work_instruction",
        owner="sam", review_due_on="2026-12-01",
    )  # fmt: skip
    documents.approve_document(foundry, ACTOR, "WI-1", "lee", "APR-1")
    review = quality_review.management_review(foundry, "2026-12-25")
    assert review["as_of"] == "2026-12-25"
    by_signal = {(s["area"], s["signal"]): s for s in review["signals"]}
    assert by_signal[("calibration", "never_calibrated")]["items"] == ["PYR-1"]
    assert by_signal[("documents", "review_overdue")]["items"] == ["WI-1"]
    assert "calibration" in review["areas_needing_action"]
    assert review["signal_total"] >= 2
    assert len(review["sources"]) == 15
    assert by_signal[("internal_audit", "areas_not_covered")]["count"] == 9
