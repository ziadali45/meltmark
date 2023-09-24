"""Warranty: decision discipline, pareto shares, stale claims."""

from pathlib import Path

import pytest

from meltmark import exporting, transfer, warranty
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def test_decision_discipline(foundry: Store) -> None:
    warranty.register_claim(foundry, ACTOR, "WC-1", "ACME", "PH-100", "porosity", 10,
                            reported_on="2027-01-05", heat_code="H-1")  # fmt: skip
    with pytest.raises(ConflictError, match="exceeds claimed"):
        warranty.decide_claim(foundry, ACTOR, "WC-1", "accepted", quantity_confirmed=11)
    with pytest.raises(ConflictError, match="confirmed quantity"):
        warranty.decide_claim(foundry, ACTOR, "WC-1", "accepted")
    with pytest.raises(ConflictError, match="resolution"):
        warranty.decide_claim(foundry, ACTOR, "WC-1", "rejected")
    accepted = warranty.decide_claim(foundry, ACTOR, "WC-1", "accepted",
                                     quantity_confirmed=8, claim_cost_cents=40_000)  # fmt: skip
    assert accepted["status"] == "accepted"
    closed = warranty.decide_claim(foundry, ACTOR, "WC-1", "closed", closed_on="2027-02-01")
    assert closed["quantity_confirmed"] == 8
    with pytest.raises(ConflictError, match="cannot move"):
        warranty.decide_claim(foundry, ACTOR, "WC-1", "investigating")


def test_pareto_and_report(foundry: Store) -> None:
    warranty.register_claim(foundry, ACTOR, "WC-1", "ACME", "PH-100", "porosity", 10,
                            reported_on="2027-01-05")  # fmt: skip
    warranty.decide_claim(foundry, ACTOR, "WC-1", "accepted", quantity_confirmed=8,
                          claim_cost_cents=40_000)  # fmt: skip
    warranty.register_claim(foundry, ACTOR, "WC-2", "ACME", "PH-100", "crack", 4,
                            reported_on="2027-01-20")  # fmt: skip
    warranty.decide_claim(foundry, ACTOR, "WC-2", "accepted", quantity_confirmed=2,
                          claim_cost_cents=10_000)  # fmt: skip
    warranty.register_claim(foundry, ACTOR, "WC-3", "ACME", "PH-200", "surface", 3,
                            reported_on="2027-01-25")  # fmt: skip
    pareto = warranty.failure_pareto(foundry)
    assert [p["failure_mode"] for p in pareto] == ["porosity", "crack"]
    assert pareto[0]["share_bp"] == 8_000
    assert pareto[1]["cumulative_bp"] == 10_000
    report = warranty.warranty_report(foundry, as_of="2027-03-15")
    assert report["claims"] == 3
    assert report["open_claims"] == 1
    assert report["cost_cents"] == 50_000
    assert [c["code"] for c in report["stale_open"]] == ["WC-3"]
    trend = warranty.monthly_trend(foundry)
    assert trend[0]["period"] == "2027-01"
    assert trend[0]["claimed"] == 17


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    warranty.register_claim(foundry, ACTOR, "WC-1", "ACME", "PH-100", "leakage", 5,
                            reported_on="2027-01-05")  # fmt: skip
    warranty.decide_claim(foundry, ACTOR, "WC-1", "accepted", quantity_confirmed=5,
                          claim_cost_cents=25_000)  # fmt: skip
    bundle = exporting.export_bundle(foundry)
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, ACTOR, bundle)
        assert result["errors"] == []
        claim = warranty.get_claim(fresh, "WC-1")
        assert claim["status"] == "accepted"
        assert claim["claim_cost_cents"] == 25_000
    finally:
        fresh.close()
