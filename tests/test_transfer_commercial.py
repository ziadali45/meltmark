from pathlib import Path

from meltmark import credit_notes as credits
from meltmark import exporting, transfer
from meltmark import goods_receipts as receipts
from meltmark import invoices as billing
from meltmark import nonconformances as ncrs
from meltmark import payments as pays
from meltmark import purchasing as buys
from meltmark import quotations as quotes
from meltmark import quote_decisions as decisions
from meltmark import scheduling as calendar
from meltmark.store import Store
from seed import ACTOR
from test_invoices import dispatched_shipment
from test_rate_cards import make_card
from test_suppliers import make_supplier

SECTIONS = [
    "rate_cards",
    "suppliers",
    "quotations",
    "purchase_orders",
    "goods_receipts",
    "shipments",
    "invoices",
    "credit_notes",
    "payments",
    "schedule_entries",
]


def test_commercial_chain_round_trip(store: Store, tmp_path: Path) -> None:
    dispatched_shipment(store)
    make_card(store)
    quotes.create_quotation(store, ACTOR, "Q-1", "ACME", "2027-01-31", 45, rate_card_code="RC-1")
    quotes.add_line(store, ACTOR, "Q-1", "PH-100", "GJL250", 100, 12_500, 5_200)
    decisions.send_quotation(store, ACTOR, "Q-1")
    decisions.accept_quotation(store, ACTOR, "Q-1", as_of="2027-01-10")
    make_supplier(store)
    buys.create_purchase_order(store, ACTOR, "PO-1", "FERRO-CO", "2027-01-20")
    buys.add_po_line(store, ACTOR, "PO-1", "scrap", 2_000_000, 40, grade="heavy melt")
    buys.send_purchase_order(store, ACTOR, "PO-1", at="2027-01-02T08:00:00+00:00")
    receipts.receive_goods(store, ACTOR, "GR-1", "PO-1", 1, "SCR-9", 1_200_000)
    billing.create_invoice(store, ACTOR, "INV-1", "SH-1", tax_bp=2_000)
    billing.issue_invoice(store, ACTOR, "INV-1", issued_at="2027-01-05", terms_days=30)
    ncrs.raise_ncr(store, ACTOR, "NCR-1", "LOT-1", "porosity", "major", "voids")
    credits.create_credit_note(
        store,
        ACTOR,
        "CN-1",
        "ACME",
        1_000,
        "porous casting",
        invoice_code="INV-1",
        ncr_code="NCR-1",
    )
    credits.apply_credit_note(store, ACTOR, "CN-1")
    pays.record_payment(store, ACTOR, "PAY-1", "ACME", 5_000, received_at="2027-01-20")
    pays.allocate_payment(store, ACTOR, "PAY-1")
    calendar.book_entry(
        store,
        ACTOR,
        "SCH-1",
        "maintenance",
        "2027-02-01T08:00:00+00:00",
        "2027-02-01T12:00:00+00:00",
        asset_kind="furnace",
        asset_code="F1",
        title="Inspect lining",
    )
    calendar.reschedule_entry(
        store,
        ACTOR,
        "SCH-1",
        "2027-02-02T08:00:00+00:00",
        "2027-02-02T12:00:00+00:00",
        "crew unavailable",
    )
    bundle = exporting.export_bundle(store)
    restored = Store(tmp_path / "restored.db")
    try:
        result = transfer.import_bundle(restored, "sam", bundle)
        assert result["errors"] == []
        assert all(result["imported"][section] >= 1 for section in SECTIONS)
        exported = exporting.export_bundle(restored)
        without_audit = [{k: v for k, v in b.items() if k != "audit"} for b in (exported, bundle)]
        assert without_audit[0] == without_audit[1]
        assert len(exported["audit"]) > len(bundle["audit"])  # append-only, plus import rows
        assert billing.get_invoice(restored, "INV-1")["balance_cents"] == 10_556
    finally:
        restored.close()
