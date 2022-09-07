from meltmark import goods_receipts, supplier_reports
from meltmark.store import Store
from seed import ACTOR
from test_goods_receipts import sent_po


def test_supplier_spend_and_lead_time(store: Store) -> None:
    sent_po(store)  # ordered 2027-01-02, scrap due 2027-01-18, ferroalloy undated
    goods_receipts.receive_goods(
        store, ACTOR, "GR-1", "PO-1", 1, "SCR-9", 2_000_000, at="2027-01-16T08:00:00+00:00"
    )
    goods_receipts.receive_goods(
        store,
        ACTOR,
        "GR-2",
        "PO-1",
        2,
        "FESI-1",
        25_000,
        cert_ref="CERT-9",
        chemistry_bp={"Si": 7_500},
        at="2027-01-20T08:00:00+00:00",
    )
    report = supplier_reports.supplier_performance(store)
    (row,) = report["suppliers"]
    assert row["supplier_code"] == "FERRO-CO"
    assert row["purchase_orders"] == 1
    assert row["ordered_value_cents"] == 80_000 + 16_000
    assert row["received_value_cents"] == 80_000 + 8_000
    assert row["outstanding_g"] == 25_000
    assert row["receipts"] == 2
    assert row["avg_lead_days_x100"] == 1_600  # 14 and 18 days
    # Scrap arrived before its delivery date; ferroalloy fell back to the
    # order expected date 2027-01-20 and landed on it.
    assert row["on_time_bp"] == 10_000
    windowed = supplier_reports.supplier_performance(
        store, since="2027-01-18T00:00:00+00:00", until="2027-02-01T00:00:00+00:00"
    )
    assert windowed["suppliers"][0]["receipts"] == 1
