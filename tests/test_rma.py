import pytest

from meltmark import invoices, rma, shipments
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_accepted_lot


def shipped(store: Store) -> None:
    seed_accepted_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 4)
    shipments.dispatch_shipment(store, ACTOR, "SH-1", at="2026-12-27T08:00:00+00:00")
    shipments.deliver_shipment(store, ACTOR, "SH-1", at="2026-12-28T08:00:00+00:00")


def test_return_authorisation_limits(store: Store) -> None:
    shipped(store)
    with pytest.raises(ConflictError, match="already claimed"):
        rma.authorise_return(store, ACTOR, "RMA-1", "SH-1", {"LOT-1": 5}, "crack")
    ret = rma.authorise_return(store, ACTOR, "RMA-1", "SH-1", {"LOT-1": 2}, "crack")
    assert ret["status"] == "authorised"
    assert ret["customer_code"] == "ACME"
    with pytest.raises(ConflictError, match="already claimed"):
        rma.authorise_return(store, ACTOR, "RMA-2", "SH-1", {"LOT-1": 3}, "porosity")
    rma.reject_return(store, ACTOR, "RMA-1", "customer kept the castings")
    again = rma.authorise_return(store, ACTOR, "RMA-2", "SH-1", {"LOT-1": 4}, "porosity")
    assert again["authorised_quantity"] == 4
    assert [r["code"] for r in rma.list_returns(store, status="authorised")] == ["RMA-2"]


def test_receive_disposition_credit_and_close(store: Store) -> None:
    shipped(store)
    invoices.create_invoice(store, ACTOR, "INV-1", "SH-1", tax_bp=0)
    invoices.issue_invoice(store, ACTOR, "INV-1")
    rma.authorise_return(store, ACTOR, "RMA-1", "SH-1", {"LOT-1": 2}, "crack", invoice_code="INV-1")
    with pytest.raises(ConflictError, match="cannot receive 3"):
        rma.receive_return(store, ACTOR, "RMA-1", {"LOT-1": 3})
    received = rma.receive_return(store, ACTOR, "RMA-1", {"LOT-1": 2})
    assert received["received_quantity"] == 2
    with pytest.raises(ConflictError, match="pending lots: LOT-1"):
        rma.close_return(store, ACTOR, "RMA-1")
    with pytest.raises(ValidationError, match="credit note code"):
        rma.set_disposition(store, ACTOR, "RMA-1", "LOT-1", "credit")
    done = rma.set_disposition(store, ACTOR, "RMA-1", "LOT-1", "credit", credit_note_code="CN-1")
    line = done["lines"][0]
    assert line["disposition"] == "credit"
    assert line["credit_note_code"] == "CN-1"
    note = store.one("SELECT * FROM credit_notes WHERE code = 'CN-1'")
    assert note is not None
    assert note["amount_cents"] == 2 * 4_599
    assert note["return_ref"] == "RMA-1"
    closed = rma.close_return(store, ACTOR, "RMA-1")
    assert closed["status"] == "closed"


def test_return_rate_report(store: Store) -> None:
    shipped(store)
    rma.authorise_return(store, ACTOR, "RMA-1", "SH-1", {"LOT-1": 1}, "surface")
    rma.receive_return(store, ACTOR, "RMA-1", {"LOT-1": 1})
    rma.set_disposition(store, ACTOR, "RMA-1", "LOT-1", "rework")
    report = rma.return_rate_report(store)
    assert report["by_customer"] == [
        {"customer_code": "ACME", "shipped": 4, "returned": 1, "return_rate_bp": 2_500}
    ]
    assert report["by_alloy"][0]["alloy_code"] == "GJL250"
    assert report["by_alloy"][0]["return_rate_bp"] == 2_500
