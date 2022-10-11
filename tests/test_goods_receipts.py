import pytest

from meltmark import goods_receipts, materials, purchasing
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR
from test_purchasing import add_scrap_line, draft_po


def sent_po(store: Store) -> None:
    draft_po(store)
    add_scrap_line(store)
    purchasing.add_po_line(store, ACTOR, "PO-1", "ferroalloy", 50_000, 320, grade="FeSi75")
    purchasing.send_purchase_order(store, ACTOR, "PO-1", at="2027-01-02T08:00:00+00:00")


def test_partial_then_full_receipt(store: Store) -> None:
    sent_po(store)
    receipt = goods_receipts.receive_goods(
        store, ACTOR, "GR-1", "PO-1", 1, "SCR-9", 1_200_000, at="2027-01-15T08:00:00+00:00"
    )
    assert receipt["purchase_order_status"] == "partially_received"
    assert receipt["material_lot_code"] == "SCR-9"
    lot = materials.get_lot(store, "SCR-9")
    assert lot["supplier_code"] == "FERRO-CO"
    assert lot["cost_cents_per_kg"] == 40
    assert lot["remaining_g"] == 1_200_000
    order = purchasing.get_purchase_order(store, "PO-1")
    assert order["lines"][0]["outstanding_g"] == 800_000
    with pytest.raises(ConflictError, match="outstanding"):
        goods_receipts.receive_goods(store, ACTOR, "GR-2", "PO-1", 1, "SCR-10", 800_001)
    goods_receipts.receive_goods(
        store, ACTOR, "GR-2", "PO-1", 1, "SCR-10", 800_000, at="2027-01-16T08:00:00+00:00"
    )
    last = goods_receipts.receive_goods(
        store,
        ACTOR,
        "GR-3",
        "PO-1",
        2,
        "FESI-1",
        50_000,
        cert_ref="CERT-77",
        chemistry_bp={"Si": 7_500},
        at="2027-01-17T08:00:00+00:00",
    )
    assert last["purchase_order_status"] == "received"
    assert materials.get_lot(store, "FESI-1")["cert_ref"] == "CERT-77"
    assert [row["code"] for row in goods_receipts.list_receipts(store, "PO-1")] == [
        "GR-1",
        "GR-2",
        "GR-3",
    ]
    with pytest.raises(ConflictError, match="nothing to receive"):
        goods_receipts.receive_goods(store, ACTOR, "GR-4", "PO-1", 1, "SCR-11", 1)


def test_ferroalloy_needs_certificate(store: Store) -> None:
    sent_po(store)
    with pytest.raises(ValidationError, match="certificate reference"):
        goods_receipts.receive_goods(store, ACTOR, "GR-1", "PO-1", 2, "FESI-1", 10_000)
    with pytest.raises(ValidationError, match="certified chemistry"):
        goods_receipts.receive_goods(
            store, ACTOR, "GR-1", "PO-1", 2, "FESI-1", 10_000, cert_ref="CERT-1"
        )
    assert materials.list_lots(store, kind="ferroalloy") == []
