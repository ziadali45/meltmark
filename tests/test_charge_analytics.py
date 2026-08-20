"""Charge analytics: material mix, heat cost and returns
share over recorded charge lines."""

from meltmark import charge_analytics
from meltmark.store import Store


def _seed(store: Store) -> None:
    store.conn.execute("PRAGMA foreign_keys = OFF")
    for code in ("H-1", "H-2"):
        store.conn.execute(
            "INSERT INTO heats (code, furnace_id, alloy_id, status, created_at) "
            "VALUES (?, 1, 1, 'poured', '2026-01-01T00:00:00+00:00')",
            (code,),
        )
    lines = [
        (1, "pig_iron", 600_000, 55),
        (1, "returns", 400_000, 20),
        (2, "pig_iron", 500_000, 55),
    ]
    for heat_id, kind, mass_g, cents in lines:
        store.conn.execute(
            "INSERT INTO charge_lines (heat_id, kind, description, mass_g, "
            "cost_cents_per_kg) VALUES (?, ?, ?, ?, ?)",
            (heat_id, kind, kind, mass_g, cents),
        )
    store.conn.commit()


def test_kind_mix(store: Store) -> None:
    _seed(store)
    kinds = charge_analytics.kind_profiles(store)
    assert kinds[0]["kind"] == "pig_iron"
    assert kinds[0]["mass_g"] == 1_100_000
    assert kinds[0]["share_bp"] == 7333
    assert kinds[0]["avg_cents_per_kg"] == 55


def test_heat_cost_and_returns(store: Store) -> None:
    _seed(store)
    report = charge_analytics.report(store)
    assert report["mass_g"] == 1_500_000
    assert report["returns_share_bp"] == 2666
    assert report["heats_without_returns"] == ["H-2"]
    heats = charge_analytics.heat_profiles(store)
    assert heats[0]["heat_code"] == "H-1"
    assert heats[0]["returns_share_bp"] == 4000


def test_empty_charge(store: Store) -> None:
    report = charge_analytics.report(store)
    assert report["lines"] == 0
    assert report["dominant_kind"] is None
    assert report["heats_without_returns"] == []
