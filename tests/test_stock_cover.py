"""Stock cover against open orders."""

from meltmark import stock_cover
from meltmark.store import Store


def test_short_cover_named(foundry: Store) -> None:
    report = stock_cover.stock_cover(foundry)
    assert report["total_open_demand"] == 40
    assert "PH-100" in report["short_cover_parts"]
