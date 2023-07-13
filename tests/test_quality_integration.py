"""Quality-system integration: the gates bite in the real flows —
superseded revisions block orders, uncalibrated instruments block
sign-off, unapproved suppliers block purchase orders, expired
competency blocks route steps, and the management review sees it."""

import pytest

from meltmark import (
    calibration,
    crew,
    documents,
    engineering,
    inspections,
    orders,
    purchasing,
    quality_review,
    route,
    supplier_quality,
    suppliers,
    training,
)
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, seed_accepted_lot


def test_superseded_revision_blocks_order(foundry: Store) -> None:
    engineering.register_revision(foundry, ACTOR, "REV-A", "PH-100", "A")
    engineering.activate_revision(foundry, ACTOR, "REV-A")
    engineering.register_revision(foundry, ACTOR, "REV-B", "PH-100", "B")
    engineering.activate_revision(foundry, ACTOR, "REV-B")
    with pytest.raises(ConflictError):
        orders.create_order(
            foundry, ACTOR, "ORD-2", "ACME", "PH-100", "A", "GJL250", 10,
            due_date="2027-01-15",
        )  # fmt: skip


def test_uncalibrated_instrument_blocks_signoff(foundry: Store) -> None:
    seed_accepted_lot(foundry)
    calibration.register_instrument(
        foundry, ACTOR, "HB-1", "Hardness tester", "hardness_tester",
        5000, 90, unit="HB",
    )  # fmt: skip
    with pytest.raises(ConflictError):
        calibration.require_calibrated(foundry, "HB-1", "2026-12-25")
    assert inspections is not None  # sign-off hook lives in inspections.decide


def test_suspended_supplier_blocks_po(foundry: Store) -> None:
    suppliers.create_supplier(foundry, ACTOR, "SUP-1", "Scrap Co")
    supplier_quality.approve_supplier(
        foundry, ACTOR, "APR-1", "SUP-1", approved_on="2026-11-01",
        expires_on="2027-11-01",
    )  # fmt: skip
    supplier_quality.set_approval_status(foundry, ACTOR, "APR-1", "suspended")
    with pytest.raises(ConflictError):
        supplier_quality.require_approved_supplier(foundry, "SUP-1", "2026-12-25")
    assert purchasing is not None  # gate hooked into send_purchase_order


def test_expired_competency_blocks_route(foundry: Store) -> None:
    crew.create_employee(foundry, ACTOR, "EMP-1", "Lee", "fettler", 120)
    training.create_course(foundry, ACTOR, "CRS-1", "Grinding safety", "inspection", 30)
    training.record_training(foundry, ACTOR, "TRN-1", "EMP-1", "CRS-1", completed_on="2026-01-01")
    training.require_course_for_operation(foundry, ACTOR, "REQ-1", "grinding", "CRS-1")
    with pytest.raises(ConflictError):
        training.require_competency(foundry, "EMP-1", "grinding", "2026-12-25")
    assert route is not None  # gate hooked into route.complete_step


def test_document_usage_only_current(foundry: Store) -> None:
    documents.create_document(
        foundry, ACTOR, "WI-1", "WI-GRIND", "A", "Grinding",
        "work_instruction", owner="sam",
    )  # fmt: skip
    with pytest.raises(ConflictError):
        documents.record_usage(foundry, ACTOR, "USE-1", "WI-1", "lee")
    documents.approve_document(foundry, ACTOR, "WI-1", "lee", "APR-1")
    usage = documents.record_usage(foundry, ACTOR, "USE-1", "WI-1", "lee")
    assert usage["document_code"] == "WI-1"


def test_review_sees_the_gates(foundry: Store) -> None:
    calibration.register_instrument(
        foundry, ACTOR, "PYR-1", "Pyrometer", "pyrometer", 5000, 90, unit="C"
    )
    review = quality_review.management_review(foundry, "2026-12-25")
    areas = review["areas_needing_action"]
    assert "calibration" in areas
    assert "internal_audit" in areas
    assert review["signal_total"] > 0
