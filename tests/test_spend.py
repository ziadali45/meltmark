"""Purchasing spend: supplier shares, Herfindahl
concentration, material kinds and unfilled orders."""

from meltmark import spend
from meltmark.store import Store


def _supplier(store: Store, code: str) -> int:
    supplier_id = store.conn.execute(
        "INSERT INTO suppliers (code, name, created_at) VALUES (?, ?, '2026-01-01T00:00:00+00:00')",
        (code, code),
    ).lastrowid
    store.conn.commit()
    return int(supplier_id or 0)


def _order(
    store: Store,
    code: str,
    supplier_id: int,
    status: str,
    kind: str,
    quantity_g: int,
    received_g: int,
    unit_cost: int,
) -> None:
    po_id = store.conn.execute(
        "INSERT INTO purchase_orders (code, supplier_id, status, created_at) "
        "VALUES (?, ?, ?, '2026-01-01T00:00:00+00:00')",
        (code, supplier_id, status),
    ).lastrowid
    store.conn.execute(
        "INSERT INTO po_lines (po_id, line_no, kind, quantity_g, "
        "received_g, unit_cost_cents_per_kg) VALUES (?, 1, ?, ?, ?, ?)",
        (po_id, kind, quantity_g, received_g, unit_cost),
    )
    store.conn.commit()


def test_concentration_bands() -> None:
    assert spend.concentration_band(None) == "no_spend"
    assert spend.concentration_band(3000) == "highly_concentrated"
    assert spend.concentration_band(2000) == "moderately_concentrated"
    assert spend.concentration_band(500) == "spread"


def test_supplier_shares_and_concentration(store: Store) -> None:
    first = _supplier(store, "SUP-1")
    second = _supplier(store, "SUP-2")
    _order(store, "PO-1", first, "sent", "pig_iron", 10_000_000, 10_000_000, 40)
    _order(store, "PO-2", second, "sent", "scrap", 10_000_000, 2_000_000, 40)
    _order(store, "PO-3", second, "draft", "scrap", 99_000_000, 0, 40)
    profiles = spend.supplier_profiles(store)
    assert [p["supplier_code"] for p in profiles] == ["SUP-1", "SUP-2"]
    assert profiles[0]["share_bp"] == 5000
    assert spend.herfindahl_bp(profiles) == 5000
    report = spend.report(store)
    assert report["orders"] == 2
    assert report["concentration"] == "highly_concentrated"
    assert report["top_three_share_bp"] == 10_000
    assert report["largely_unfilled_orders"] == ["PO-2"]


def test_kind_profiles(store: Store) -> None:
    supplier = _supplier(store, "SUP-1")
    _order(store, "PO-1", supplier, "sent", "pig_iron", 10_000_000, 10_000_000, 60)
    _order(store, "PO-2", supplier, "sent", "alloy", 1_000_000, 0, 300)
    kinds = spend.kind_profiles(store)
    assert kinds[0]["kind"] == "pig_iron"
    assert kinds[0]["share_bp"] == 6666
    assert kinds[1]["ordered_cents"] == 300_000


def test_empty_store(store: Store) -> None:
    report = spend.report(store)
    assert report["orders"] == 0
    assert report["herfindahl_bp"] is None
    assert report["concentration"] == "no_spend"
    assert report["single_source"] is False
