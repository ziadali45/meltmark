"""Supplier PPAP linkage: receipt before approval, expiry judged on
the day, overdue and uncovered-supplier reporting, bundle trip."""

from pathlib import Path

import pytest

from meltmark import ppap, purchasing, supplier_ppap, suppliers
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _supplier(store: Store) -> None:
    suppliers.create_supplier(store, ACTOR, "SUP-1", "Pig Iron Co")
    ppap.create_submission(store, ACTOR, "PPAP-1", "PH-100", "ACME", level=3)


def test_link_lifecycle_and_cover(store: Store) -> None:
    _supplier(store)
    link = supplier_ppap.create_link(
        store,
        ACTOR,
        "SL-1",
        "SUP-1",
        "material",
        submission_code="PPAP-1",
        due_on="2027-02-01",
    )
    assert link["part_number"] == "PH-100"
    assert link["covers"] is False
    with pytest.raises(ConflictError, match="record receipt"):
        supplier_ppap.set_link_status(store, ACTOR, "SL-1", "approved", on="2027-01-20")
    supplier_ppap.set_link_status(store, ACTOR, "SL-1", "received", on="2027-01-20")
    approved = supplier_ppap.set_link_status(
        store, ACTOR, "SL-1", "approved", on="2027-01-25", expires_on="2027-12-31"
    )
    assert approved["approved_on"] == "2027-01-25"
    assert supplier_ppap.get_link(store, "SL-1", as_of="2027-06-01")["covers"] is True
    expired = supplier_ppap.get_link(store, "SL-1", as_of="2028-02-01")
    assert expired["expired"] is True
    assert expired["covers"] is False


def test_report_overdue_and_uncovered(store: Store) -> None:
    _supplier(store)
    supplier_ppap.create_link(
        store, ACTOR, "SL-1", "SUP-1", "material", part_number="PH-100", due_on="2027-01-01"
    )
    purchasing.create_purchase_order(store, ACTOR, "PO-1", "SUP-1")
    purchasing.add_po_line(store, ACTOR, "PO-1", "scrap", 100_000, 40)
    purchasing.send_purchase_order(store, ACTOR, "PO-1", at="2027-01-02T08:00:00+00:00")
    report = supplier_ppap.supplier_ppap_report(store, as_of="2027-03-01")
    assert [link["code"] for link in report["overdue"]] == ["SL-1"]
    assert report["uncovered_suppliers"] == [{"supplier_code": "SUP-1", "open_orders": 1}]
    supplier_ppap.set_link_status(store, ACTOR, "SL-1", "received", on="2027-03-02")
    supplier_ppap.set_link_status(store, ACTOR, "SL-1", "approved", on="2027-03-05")
    report = supplier_ppap.supplier_ppap_report(store, as_of="2027-03-10")
    assert report["covering"] == 1
    assert report["uncovered_suppliers"] == []


def test_bundle_round_trip(store: Store, tmp_path: Path) -> None:
    _supplier(store)
    supplier_ppap.create_link(store, ACTOR, "SL-1", "SUP-1", "process", submission_code="PPAP-1")
    supplier_ppap.set_link_status(store, ACTOR, "SL-1", "received", on="2027-01-20")
    supplier_ppap.set_link_status(store, ACTOR, "SL-1", "approved", on="2027-01-25")
    fresh = bundle_round_trip(store, tmp_path)
    try:
        restored = supplier_ppap.get_link(fresh, "SL-1", as_of="2027-06-01")
        assert restored["supplier_code"] == "SUP-1"
        assert restored["submission_code"] == "PPAP-1"
        assert restored["covers"] is True
    finally:
        fresh.close()
