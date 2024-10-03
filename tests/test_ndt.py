"""NDT examinations: completion derives its result from indication
dispositions, closed examinations refuse indications, and the report
prices the reject rate."""

from pathlib import Path

import pytest

from meltmark import ndt
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _examination(store: Store, code: str = "NDT-1") -> None:
    ndt.create_examination(
        store, ACTOR, code, "PH-100", "radiography", 10,
        standard="ASTM E446", inspector="lee", examined_on="2027-01-10",
    )  # fmt: skip


def test_completion_derives_result_from_indications(foundry: Store) -> None:
    _examination(foundry)
    ndt.add_indication(foundry, ACTOR, "IND-1", "NDT-1", "porosity", "monitor",
                       size_milli_mm=2_500, location="boss")  # fmt: skip
    ndt.add_indication(foundry, ACTOR, "IND-2", "NDT-1", "shrinkage", "repair")
    done = ndt.complete_examination(foundry, ACTOR, "NDT-1", "2027-01-12")
    assert done["result"] == "accept_with_repair"
    assert done["indication_count"] == 2
    assert done["reject_count"] == 0
    with pytest.raises(ConflictError, match="only an open examination completes"):
        ndt.complete_examination(foundry, ACTOR, "NDT-1")
    with pytest.raises(ConflictError, match="recorded while it is open"):
        ndt.add_indication(foundry, ACTOR, "IND-3", "NDT-1", "crack", "reject")


def test_reject_indication_rejects_examination(foundry: Store) -> None:
    _examination(foundry)
    ndt.add_indication(foundry, ACTOR, "IND-1", "NDT-1", "crack", "reject", size_milli_mm=8_000)
    ndt.add_indication(foundry, ACTOR, "IND-2", "NDT-1", "porosity", "accept")
    done = ndt.complete_examination(foundry, ACTOR, "NDT-1", "2027-01-11")
    assert done["result"] == "reject"
    assert done["reject_count"] == 1


def test_clean_examination_accepts_and_cancel_needs_reason(foundry: Store) -> None:
    _examination(foundry)
    done = ndt.complete_examination(foundry, ACTOR, "NDT-1", "2027-01-10")
    assert done["result"] == "accept"
    _examination(foundry, "NDT-2")
    with pytest.raises(ValidationError, match="needs a reason"):
        ndt.cancel_examination(foundry, ACTOR, "NDT-2", "  ")
    cancelled = ndt.cancel_examination(foundry, ACTOR, "NDT-2", "wrong standard quoted")
    assert cancelled["status"] == "cancelled"
    with pytest.raises(ValidationError, match="before examined on"):
        _examination(foundry, "NDT-3")
        ndt.complete_examination(foundry, ACTOR, "NDT-3", "2027-01-01")


def test_create_validates_method_quantity_and_lot(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="ndt method"):
        ndt.create_examination(foundry, ACTOR, "NDT-1", "PH-100", "xray", 10)
    with pytest.raises(ValidationError, match="at least 1"):
        ndt.create_examination(foundry, ACTOR, "NDT-1", "PH-100", "visual", 0)
    with pytest.raises(NotFoundError, match="lot not found"):
        ndt.create_examination(foundry, ACTOR, "NDT-1", "PH-100", "visual", 1, lot_code="NOPE")


def test_report_reject_rate_and_worst_parts(foundry: Store) -> None:
    _examination(foundry)
    ndt.add_indication(foundry, ACTOR, "IND-1", "NDT-1", "crack", "reject")
    ndt.add_indication(foundry, ACTOR, "IND-2", "NDT-1", "crack", "reject")
    ndt.complete_examination(foundry, ACTOR, "NDT-1", "2027-01-11")
    ndt.create_examination(foundry, ACTOR, "NDT-2", "PH-200", "ultrasonic", 5,
                           examined_on="2027-01-12")  # fmt: skip
    ndt.complete_examination(foundry, ACTOR, "NDT-2", "2027-01-12")
    report = ndt.ndt_report(foundry)
    assert report["examinations"] == 2
    assert report["completed"] == 2
    assert report["rejected"] == 1
    assert report["reject_rate_bp"] == 5_000
    assert report["worst_parts"] == [{"part_number": "PH-100", "reject_indications": 2}]
    by_method = {row["method"]: row for row in report["by_method"]}
    assert by_method["radiography"]["rejected"] == 1
    assert by_method["ultrasonic"]["completed"] == 1
    listed = ndt.list_examinations(foundry, method="radiography")
    assert [row["code"] for row in listed] == ["NDT-1"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _examination(foundry)
    ndt.add_indication(foundry, ACTOR, "IND-1", "NDT-1", "shrinkage", "repair")
    ndt.complete_examination(foundry, ACTOR, "NDT-1", "2027-01-12")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        restored = ndt.get_examination(fresh, "NDT-1")
        assert restored["result"] == "accept_with_repair"
        assert restored["indications"][0]["kind"] == "shrinkage"
        assert restored["standard"] == "ASTM E446"
    finally:
        fresh.close()
