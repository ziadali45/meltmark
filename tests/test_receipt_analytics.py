"""Receipt analytics: certificate coverage and
uncertified receipts."""

from meltmark import receipt_analytics
from meltmark.store import Store


def _seed(store: Store) -> None:
    store.conn.execute("PRAGMA foreign_keys = OFF")
    store.conn.execute(
        "INSERT INTO suppliers (code, name, created_at) "
        "VALUES ('SUP-1', 'Acme', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO material_lots (code, kind, supplier, supplier_id, "
        "received_g, remaining_g, received_at, created_at) VALUES "
        "('LOT-1', 'pig_iron', 'Acme', 1, 4000, 4000, '2026-01-01', "
        "'2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO goods_receipts (code, po_line_id, material_lot_id, "
        "mass_g, cert_ref, received_at, actor, created_at) VALUES "
        "('GR-1', 1, 1, 3000, 'CERT-1', '2026-01-01', 'test', "
        "'2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO goods_receipts (code, po_line_id, material_lot_id, "
        "mass_g, cert_ref, received_at, actor, created_at) VALUES "
        "('GR-2', 1, 1, 1000, '', '2026-01-02', 'test', "
        "'2026-01-01T00:00:00+00:00')"
    )
    store.conn.commit()


def test_certificate_coverage(store: Store) -> None:
    _seed(store)
    report = receipt_analytics.report(store)
    assert report["receipts"] == 2
    assert report["certified_bp"] == 7500
    assert report["uncertified"] == ["GR-2"]
    assert report["uncertified_mass_g"] == 1000


def test_supplier_profiles(store: Store) -> None:
    _seed(store)
    profiles = receipt_analytics.supplier_profiles(store)
    assert profiles[0]["supplier_code"] == "SUP-1"
    assert profiles[0]["mass_g"] == 4000
