"""Supplier quality: audits, approved list gating, 8D corrective
actions and computed scorecards."""

import pytest

from meltmark import goods_receipts, purchasing, supplier_quality, suppliers
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def _supplier(store: Store) -> None:
    suppliers.create_supplier(store, ACTOR, "SUP-1", "Scrap Co", lead_time_days=7)


def test_audit_score_and_result_must_agree(foundry: Store) -> None:
    _supplier(foundry)
    with pytest.raises(ValidationError, match="at least 80"):
        supplier_quality.record_audit(foundry, ACTOR, "AUD-0", "SUP-1", 7000, "pass")
    audit = supplier_quality.record_audit(
        foundry, ACTOR, "AUD-1", "SUP-1", 8600, "pass",
        audited_on="2026-11-01", auditor="lee", next_due_on="2027-11-01",
    )  # fmt: skip
    assert audit["supplier_code"] == "SUP-1" and audit["score_bp"] == 8600
    assert [a["code"] for a in supplier_quality.list_audits(foundry, "SUP-1")] == ["AUD-1"]
    assert supplier_quality.list_audits(foundry, result="fail") == []


def test_approved_list_gates_purchase_orders(foundry: Store) -> None:
    _supplier(foundry)
    purchasing.create_purchase_order(foundry, ACTOR, "PO-1", "SUP-1")
    purchasing.add_po_line(foundry, ACTOR, "PO-1", "scrap", 100_000, 40)
    # Not yet adopted: no approval records, order flows.
    assert purchasing.send_purchase_order(foundry, ACTOR, "PO-1")["status"] == "sent"
    supplier_quality.approve_supplier(
        foundry, ACTOR, "APR-1", "SUP-1", scope="ingot", approved_on="2026-11-01"
    )
    purchasing.create_purchase_order(foundry, ACTOR, "PO-2", "SUP-1")
    purchasing.add_po_line(foundry, ACTOR, "PO-2", "scrap", 100_000, 40)
    with pytest.raises(ConflictError, match="not approved for scrap"):
        purchasing.send_purchase_order(foundry, ACTOR, "PO-2")
    purchasing.create_purchase_order(foundry, ACTOR, "PO-3", "SUP-1")
    purchasing.add_po_line(foundry, ACTOR, "PO-3", "ingot", 100_000, 90)
    assert purchasing.send_purchase_order(foundry, ACTOR, "PO-3")["status"] == "sent"
    supplier_quality.set_approval_status(foundry, ACTOR, "APR-1", "suspended", "audit fail")
    purchasing.create_purchase_order(foundry, ACTOR, "PO-4", "SUP-1")
    purchasing.add_po_line(foundry, ACTOR, "PO-4", "ingot", 100_000, 90)
    with pytest.raises(ConflictError, match="not approved for ingot"):
        purchasing.send_purchase_order(foundry, ACTOR, "PO-4")
    listing = supplier_quality.approved_suppliers(foundry, "2026-12-25")
    assert listing[0]["effective_status"] == "suspended"


def test_corrective_action_walks_8d_spine(foundry: Store) -> None:
    _supplier(foundry)
    action = supplier_quality.open_corrective_action(
        foundry, ACTOR, "CA-1", "SUP-1", "Wet scrap", "Moisture 8% in two loads",
        owner="lee", due_on="2027-01-31", opened_on="2026-12-20",
    )  # fmt: skip
    assert action["allowed_transitions"] == ["containment", "closed"]
    with pytest.raises(ValidationError, match="evidence"):
        supplier_quality.advance_corrective_action(foundry, ACTOR, "CA-1", "containment")
    supplier_quality.advance_corrective_action(
        foundry, ACTOR, "CA-1", "containment", "Quarantined loads, 100% moisture check"
    )
    supplier_quality.advance_corrective_action(
        foundry, ACTOR, "CA-1", "root_cause", "Uncovered bays in rain"
    )
    supplier_quality.advance_corrective_action(
        foundry, ACTOR, "CA-1", "action", "Covers fitted, drainage cleared"
    )
    supplier_quality.advance_corrective_action(
        foundry, ACTOR, "CA-1", "verification", "Three loads under 2% moisture"
    )
    closed = supplier_quality.advance_corrective_action(
        foundry, ACTOR, "CA-1", "closed", on="2027-01-15"
    )
    assert closed["status"] == "closed" and closed["closed_on"] == "2027-01-15"
    assert closed["root_cause"] == "Uncovered bays in rain"
    assert supplier_quality.list_corrective_actions(foundry, status="closed")[0]["code"] == "CA-1"


def test_scorecard_from_receipts_and_audit(foundry: Store) -> None:
    _supplier(foundry)
    supplier_quality.record_audit(
        foundry, ACTOR, "AUD-1", "SUP-1", 8000, "pass", audited_on="2026-11-01"
    )
    purchasing.create_purchase_order(foundry, ACTOR, "PO-1", "SUP-1")
    purchasing.add_po_line(foundry, ACTOR, "PO-1", "scrap", 100_000, 40, delivery_date="2026-12-20")
    purchasing.send_purchase_order(foundry, ACTOR, "PO-1")
    goods_receipts.receive_goods(
        foundry, ACTOR, "GR-1", "PO-1", 1, "SCR-1", 60_000,
        cert_ref="CERT-1", at="2026-12-19T08:00:00+00:00",
    )  # fmt: skip
    goods_receipts.receive_goods(
        foundry, ACTOR, "GR-2", "PO-1", 1, "SCR-2", 40_000, at="2026-12-23T08:00:00+00:00"
    )
    card = supplier_quality.supplier_scorecard(foundry, "SUP-1", "2026-12-25")
    assert card["delivery_bp"] == 5000  # one of two receipts on time
    assert card["quality_bp"] == (5000 + 8000) // 2  # cert share blended with audit
    assert card["price_bp"] == 10_000  # only supplier of scrap, hence cheapest
    assert card["overall_bp"] == (5000 + 6500 + 10_000) // 3
    assert card["missing_evidence"] == []
    report = supplier_quality.supplier_quality_report(foundry, "2026-12-25")
    assert report["scorecards"][0]["supplier_code"] == "SUP-1"
