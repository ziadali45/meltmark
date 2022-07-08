import pytest

from meltmark import furnaces
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store


def test_furnace_lining_lifecycle(store: Store) -> None:
    f = furnaces.create_furnace(store, "sam", "F1", "Induction 1", "induction", 1_000_000, 2)
    assert f["lining_remaining"] == 2
    with store.transaction():
        furnaces.record_heat_on_lining(store, f["id"])
        furnaces.record_heat_on_lining(store, f["id"])
    assert furnaces.get_furnace(store, "F1")["lining_remaining"] == 0
    with pytest.raises(ConflictError, match="lining is exhausted"):
        furnaces.require_available(store, "F1")
    furnaces.set_status(store, "sam", "F1", "relining")
    back = furnaces.set_status(store, "sam", "F1", "available")
    assert back["lining_heats"] == 0
    assert furnaces.require_available(store, "F1")["code"] == "F1"


def test_furnace_validation(store: Store) -> None:
    with pytest.raises(ValidationError, match="furnace capacity must be positive"):
        furnaces.create_furnace(store, "sam", "F1", "x", "induction", 0)
    with pytest.raises(ValidationError, match="kind must be one of"):
        furnaces.create_furnace(store, "sam", "F1", "x", "microwave", 1000)
    furnaces.create_furnace(store, "sam", "F1", "x", "arc", 1000)
    furnaces.set_status(store, "sam", "F1", "retired")
    with pytest.raises(ConflictError, match="furnace F1 is retired"):
        furnaces.set_status(store, "sam", "F1", "available")
    assert furnaces.list_furnaces(store, status="retired")[0]["heats"] == 0
