import pytest

from meltmark import assets, ladles, treatment
from meltmark.errors import NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_resolves_each_asset_kind(foundry: Store) -> None:
    furnace = assets.get_asset(foundry, "furnace", "F1")
    assert furnace["asset_code"] == "F1"
    assert furnace["lining_limit"] == 50
    ladles.create_ladle(foundry, ACTOR, "L-9", "Ladle 9", 100_000, lining_limit=10)
    assert assets.get_asset(foundry, "ladle", "L-9")["lining_remaining"] == 10
    treatment.create_unit(foundry, ACTOR, "OVEN-9", "Oven 9", "oven", 100_000)
    oven = assets.get_asset(foundry, "treatment_unit", "OVEN-9")
    assert oven["kind"] == "oven"
    assert oven["lining_heats"] is None


def test_unknown_asset_or_kind_fails(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="asset kind"):
        assets.get_asset(foundry, "crane", "C-1")
    with pytest.raises(NotFoundError, match="furnace not found"):
        assets.get_asset(foundry, "furnace", "NOPE")
