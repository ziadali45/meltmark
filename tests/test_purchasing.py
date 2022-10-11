import pytest

from meltmark import purchasing
from meltmark.errors import ConflictError, TransitionError
from meltmark.store import Store
from seed import ACTOR, seed_foundry
from test_suppliers import make_supplier


def draft_po(store: Store) -> dict:
    seed_foundry(store)
    make_supplier(store)
    return purchasing.create_purchase_order(store, ACTOR, "PO-1", "FERRO-CO", "2027-01-20")


def add_scrap_line(store: Store) -> dict:
    return purchasing.add_po_line(
        store, ACTOR, "PO-1", "scrap", 2_000_000, 40, grade="heavy melt", delivery_date="2027-01-18"
    )


def test_purchase_order_lines_and_send(store: Store) -> None:
    order = draft_po(store)
    assert order["status"] == "draft"
    with pytest.raises(ConflictError, match="no lines to send"):
        purchasing.send_purchase_order(store, ACTOR, "PO-1")
    order = add_scrap_line(store)
    order = purchasing.add_po_line(store, ACTOR, "PO-1", "ferroalloy", 50_000, 320, grade="FeSi75")
    assert [line["line_no"] for line in order["lines"]] == [1, 2]
    assert order["lines"][0]["ordered_value_cents"] == 80_000
    assert order["ordered_g"] == 2_050_000
    sent = purchasing.send_purchase_order(store, ACTOR, "PO-1", at="2027-01-02T08:00:00+00:00")
    assert sent["status"] == "sent"
    assert sent["ordered_at"] == "2027-01-02T08:00:00+00:00"
    with pytest.raises(ConflictError, match="lines frozen"):
        purchasing.add_po_line(store, ACTOR, "PO-1", "scrap", 1_000)
    listed = purchasing.list_purchase_orders(store, supplier_code="FERRO-CO")
    assert [(row["code"], row["lines"], row["received_g"]) for row in listed] == [("PO-1", 2, 0)]


def test_cancel_rules(store: Store) -> None:
    draft_po(store)
    add_scrap_line(store)
    purchasing.send_purchase_order(store, ACTOR, "PO-1", at="2027-01-02T08:00:00+00:00")
    cancelled = purchasing.cancel_purchase_order(store, ACTOR, "PO-1")
    assert cancelled["status"] == "cancelled"
    with pytest.raises(TransitionError, match="cancelled -> cancelled"):
        purchasing.cancel_purchase_order(store, ACTOR, "PO-1")
