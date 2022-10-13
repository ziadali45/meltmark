import pytest

from meltmark import inspections
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_inspection_plan, seed_lot


def _open(store: Store) -> None:
    seed_lot(store)
    seed_inspection_plan(store)
    inspections.open_inspection(store, ACTOR, "INSP-1", "LOT-1", "IP-1")


def test_inspection_accept_flow_with_traceability(store: Store) -> None:
    _open(store)
    inspection = inspections.get_inspection(store, "INSP-1")
    # The whole chain is on the inspection row.
    assert (inspection["order_code"], inspection["heat_code"]) == ("ORD-1", "H-1")
    assert (inspection["mold_code"], inspection["lot_code"]) == ("M-1", "LOT-1")
    assert (inspection["alloy_code"], inspection["part_number"]) == ("GJL250", "PH-100")
    assert inspection["missing_checks"] == ["bore", "hardness", "crack test"]
    with pytest.raises(ConflictError, match="unrecorded checks"):
        inspections.decide(store, ACTOR, "INSP-1", "accepted")
    inspections.record_result(store, "lee", "INSP-1", "bore", measured_value=50_020)
    inspections.record_result(store, "lee", "INSP-1", "hardness", measured_value=210)
    inspection = inspections.record_result(store, "lee", "INSP-1", "crack test", verdict="pass")
    assert [r["verdict"] for r in inspection["results"]] == ["pass", "pass", "pass"]
    assert inspection["missing_checks"] == []
    decided = inspections.decide(store, ACTOR, "INSP-1", "accepted")
    assert decided["status"] == "accepted"
    assert decided["decided_by"] == ACTOR
    with pytest.raises(ConflictError, match="already accepted"):
        inspections.decide(store, ACTOR, "INSP-1", "rejected", reason="second thoughts")


def test_inspection_failure_blocks_accept_and_reject_needs_reason(store: Store) -> None:
    _open(store)
    # 50.25 mm is above the 50.10 mm bore limit.
    inspection = inspections.record_result(store, ACTOR, "INSP-1", "bore", measured_value=50_250)
    assert inspection["failed_checks"] == ["bore"]
    inspections.record_result(store, ACTOR, "INSP-1", "hardness", measured_value=210)
    inspections.record_result(store, ACTOR, "INSP-1", "crack test", verdict="pass")
    with pytest.raises(ConflictError, match="failed checks: bore"):
        inspections.decide(store, ACTOR, "INSP-1", "accepted")
    with pytest.raises(ValidationError, match="needs a reason"):
        inspections.decide(store, ACTOR, "INSP-1", "rejected")
    decided = inspections.decide(store, ACTOR, "INSP-1", "rejected", reason="bore oversize")
    assert decided["status"] == "rejected"
    assert decided["decision_reason"] == "bore oversize"
    with pytest.raises(ConflictError, match="results are closed"):
        inspections.record_result(store, ACTOR, "INSP-1", "bore", measured_value=50_000)


def test_record_result_validation(store: Store) -> None:
    _open(store)
    with pytest.raises(ValidationError, match="no check named"):
        inspections.record_result(store, ACTOR, "INSP-1", "weight", measured_value=1)
    with pytest.raises(ValidationError, match="needs a measured value"):
        inspections.record_result(store, ACTOR, "INSP-1", "bore")
    with pytest.raises(ValidationError, match="judged from its measured value"):
        inspections.record_result(
            store, ACTOR, "INSP-1", "bore", measured_value=50_000, verdict="pass"
        )
    with pytest.raises(ValidationError, match="needs a pass/fail verdict"):
        inspections.record_result(store, ACTOR, "INSP-1", "crack test")
    with pytest.raises(ValidationError, match="takes no measured value"):
        inspections.record_result(store, ACTOR, "INSP-1", "crack test", measured_value=1)
    inspections.record_result(store, ACTOR, "INSP-1", "bore", measured_value=50_000)
    with pytest.raises(ConflictError, match="inspection result code already exists: bore"):
        inspections.record_result(store, ACTOR, "INSP-1", "bore", measured_value=50_010)
    assert [i["code"] for i in inspections.list_inspections(store, lot_code="LOT-1")] == ["INSP-1"]
    assert inspections.list_inspections(store, status="accepted") == []
