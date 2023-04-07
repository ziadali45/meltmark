"""Supplier quality: audits, approved list gating, 8D corrective
actions and computed scorecards."""

import pytest

from meltmark import purchasing, supplier_quality, suppliers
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
