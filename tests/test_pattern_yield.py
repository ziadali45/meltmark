"""Pattern yield: piece and metal yield from lots and molds."""

from meltmark import lots, pattern_yield, tooling
from meltmark.store import Store
from seed import ACTOR


def test_yield_from_shaken_out_lot(poured: Store) -> None:
    lots.shakeout_lot(poured, ACTOR, "LOT-1", "M-1", 3, quantity_scrap=1, scrap_reason="porosity")
    report = pattern_yield.pattern_yield(poured)
    assert report["total_good_pieces"] == 3
    assert report["total_scrap_pieces"] == 1
    worst = report["worst_piece_yield"][0]
    assert worst["piece_yield_bp"] == 7500
    assert worst["metal_yield_bp"] is not None


def test_pattern_without_lots_named(store: Store) -> None:
    tooling.create_tooling(store, ACTOR, "PAT-9", "pattern", "Unused pattern")
    report = pattern_yield.pattern_yield(store)
    assert report["patterns_without_lots"] == ["PAT-9"]
    assert report["worst_piece_yield"] == []
