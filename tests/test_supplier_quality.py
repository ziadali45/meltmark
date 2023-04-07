"""Supplier quality: audits, approved list gating, 8D corrective
actions and computed scorecards."""

import pytest

from meltmark import supplier_quality, suppliers
from meltmark.errors import ValidationError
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
