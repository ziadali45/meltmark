"""Mold yield by pattern report."""

from meltmark import mold_yield
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = mold_yield.mold_yield(store)
    assert report["patterns"] == []
    assert report["overall_yield_bp"] is None


def test_poured_mold_yield(poured: Store) -> None:
    report = mold_yield.mold_yield(poured)
    assert len(report["patterns"]) == 1
    pattern = report["patterns"][0]
    assert pattern["molds"] == 1
    assert pattern["casting_g"] == 4 * 12_500
    assert pattern["gating_g"] == 8_000
    assert pattern["riser_g"] == 6_000
    assert report["overall_yield_bp"] is not None
    assert 0 < report["overall_yield_bp"] < 10_000
