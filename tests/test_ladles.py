import pytest

from meltmark import ladles
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_ladle_lifecycle_and_preheat(store: Store) -> None:
    ladle = ladles.create_ladle(store, ACTOR, "L-1", "Ladle 1", 500_000, lining_limit=20)
    assert ladle["status"] == "available"
    assert ladle["lining_remaining"] == 20
    with pytest.raises(ConflictError, match="not been preheated"):
        ladles.require_pourable(store, "L-1")
    heated = ladles.record_preheat(store, ACTOR, "L-1", 900, at="2026-12-25T06:00:00+00:00")
    assert heated["preheat_temp_c"] == 900
    assert ladles.require_pourable(store, "L-1")["code"] == "L-1"
    with pytest.raises(ValidationError, match="in_use"):
        ladles.set_ladle_status(store, ACTOR, "L-1", "in_use")
    with pytest.raises(ConflictError, match="already available"):
        ladles.set_ladle_status(store, ACTOR, "L-1", "available")


def test_ladle_reline_resets_lining(store: Store) -> None:
    ladles.create_ladle(store, ACTOR, "L-1", "Ladle 1", 500_000, lining_limit=1)
    ladles.record_preheat(store, ACTOR, "L-1", 900)
    ladle = ladles.get_ladle(store, "L-1")
    with store.transaction():
        store.conn.execute("UPDATE ladles SET lining_heats = 1 WHERE id = ?", (ladle["id"],))
    with pytest.raises(ConflictError, match="lining is exhausted"):
        ladles.require_pourable(store, "L-1")
    ladles.set_ladle_status(store, ACTOR, "L-1", "relining")
    back = ladles.set_ladle_status(store, ACTOR, "L-1", "available")
    assert back["lining_heats"] == 0
    assert back["lining_remaining"] == 1


def test_ladle_rejections(store: Store) -> None:
    with pytest.raises(ValidationError, match="capacity"):
        ladles.create_ladle(store, ACTOR, "L-1", "Ladle", 0)
    ladles.create_ladle(store, ACTOR, "L-1", "Ladle", 100_000)
    with pytest.raises(ConflictError, match="already exists"):
        ladles.create_ladle(store, ACTOR, "L-1", "Again", 100_000)
    with pytest.raises(NotFoundError, match="ladle not found"):
        ladles.get_ladle(store, "NOPE")
    with pytest.raises(ValidationError, match="preheat temperature"):
        ladles.record_preheat(store, ACTOR, "L-1", 5000)
    ladles.set_ladle_status(store, ACTOR, "L-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        ladles.set_ladle_status(store, ACTOR, "L-1", "available")
    assert [row["code"] for row in ladles.list_ladles(store, status="retired")] == ["L-1"]
    assert ladles.list_ladles(store)[0]["pours"] == 0
