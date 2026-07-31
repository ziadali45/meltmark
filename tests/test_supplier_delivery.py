"""Supplier delivery adherence: on-time, late and overdue
purchase order lines ranked by supplier."""

from meltmark import supplier_delivery
from meltmark.store import Store
from seed import raw_customer


def _line(
    store: Store,
    supplier_id: int,
    po_code: str,
    delivery_date: str,
    received_at: str | None,
) -> None:
    po_id = store.conn.execute(
        "INSERT INTO purchase_orders (code, supplier_id, status, created_at) "
        "VALUES (?, ?, 'sent', '2026-01-01T00:00:00+00:00')",
        (po_code, supplier_id),
    ).lastrowid
    line_id = store.conn.execute(
        "INSERT INTO po_lines (po_id, line_no, kind, quantity_g, "
        "received_g, delivery_date) VALUES (?, 1, 'pig_iron', 100000, ?, ?)",
        (po_id, 100000 if received_at else 0, delivery_date),
    ).lastrowid
    if received_at:
        store.conn.execute(
            "INSERT INTO goods_receipts (code, po_line_id, material_lot_id, "
            "mass_g, received_at, actor, created_at) VALUES "
            "(?, ?, 1, 100000, ?, 'sam', '2026-01-01T00:00:00+00:00')",
            (f"GR-{po_code}", line_id, received_at),
        )


def _seed(store: Store) -> None:
    raw_customer(store)
    for code, name in (("SUP-1", "IronCo"), ("SUP-2", "ScrapCo")):
        store.conn.execute(
            "INSERT INTO suppliers (code, name, created_at) "
            "VALUES (?, ?, '2026-01-01T00:00:00+00:00')",
            (code, name),
        )
    _line(store, 1, "PO-1", "2027-01-10", "2027-01-09")
    _line(store, 1, "PO-2", "2027-01-10", "2027-01-14")
    _line(store, 1, "PO-3", "2027-01-20", None)
    _line(store, 1, "PO-4", "2027-02-20", None)
    _line(store, 2, "PO-5", "2027-01-05", "2027-01-05")
    store.conn.commit()


def test_delivery_adherence_by_supplier(store: Store) -> None:
    _seed(store)
    report = supplier_delivery.supplier_delivery(store, as_of="2027-02-01")
    assert report["as_of"] == "2027-02-01"
    iron, scrap = report["suppliers"]
    assert iron["supplier_code"] == "SUP-1"
    assert iron["lines"] == 4
    assert iron["on_time"] == 1
    assert iron["late"] == 1
    assert iron["overdue_outstanding"] == 1
    assert iron["total_late_days"] == 4
    assert iron["on_time_bp"] == 5000
    assert scrap["supplier_code"] == "SUP-2"
    assert scrap["on_time"] == 1
    assert scrap["on_time_bp"] == 10000
    assert [line["po_code"] for line in report["late_lines"]] == ["PO-2"]
    assert report["late_lines"][0]["late_days"] == 4
    assert [line["po_code"] for line in report["overdue_lines"]] == ["PO-3"]
    assert report["overdue_lines"][0]["overdue_days"] == 12


def test_unjudged_supplier_has_no_rate(store: Store) -> None:
    raw_customer(store)
    store.conn.execute(
        "INSERT INTO suppliers (code, name, created_at) "
        "VALUES ('SUP-1', 'IronCo', '2026-01-01T00:00:00+00:00')"
    )
    _line(store, 1, "PO-9", "2027-03-01", None)
    store.conn.commit()
    report = supplier_delivery.supplier_delivery(store, as_of="2027-02-01")
    assert report["suppliers"][0]["lines"] == 1
    assert report["suppliers"][0]["on_time_bp"] is None
    assert report["overdue_lines"] == []


def test_empty_store(store: Store) -> None:
    report = supplier_delivery.supplier_delivery(store, as_of="2027-02-01")
    assert report["suppliers"] == []
    assert report["late_lines"] == []
