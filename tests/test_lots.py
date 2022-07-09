import pytest

from meltmark import lots, molds
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry, seed_poured_mold


def test_shakeout_creates_lot_and_route(store: Store) -> None:
    seed_poured_mold(store)
    lot = lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 3, 1, scrap_reason="porosity")
    assert lot["status"] == "in_route"
    assert lot["order_code"] == "ORD-1"
    assert lot["heat_code"] == "H-1"
    assert lot["alloy_code"] == "GJL250"
    assert lot["quantity_total"] == 4
    assert lot["scrap_bp"] == 2500
    assert lot["current_step"] == "cut_off"
    assert [s["step"] for s in lot["route"]] == [
        "shakeout",
        "cut_off",
        "grinding",
        "heat_treatment",
        "machining",
        "coating",
    ]
    assert lot["route"][0]["status"] == "completed"
    assert lot["route"][0]["operator"] == ACTOR
    assert molds.get_mold(store, "M-1")["status"] == "closed"


def test_shakeout_accounting_rules(store: Store) -> None:
    seed_poured_mold(store)
    with pytest.raises(ValidationError, match="does not account for"):
        lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 3, 0)
    with pytest.raises(ValidationError, match="needs a reason code"):
        lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 3, 1)
    with pytest.raises(ValidationError, match="scrap quantity is zero"):
        lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 4, 0, scrap_reason="crack")
    with pytest.raises(ValidationError, match="scrap reason must be one of"):
        lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 3, 1, scrap_reason="bad_luck")
    lot = lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 4)
    assert lot["scrap_bp"] == 0
    with pytest.raises(ConflictError, match="only poured molds shake out"):
        lots.shakeout_lot(store, ACTOR, "LOT-2", "M-1", 4)


def test_all_scrap_lot_and_listing(store: Store) -> None:
    seed_poured_mold(store)
    lot = lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 0, 4, scrap_reason="misrun")
    assert lot["status"] == "scrapped"
    assert lot["current_step"] is None
    assert [row["code"] for row in lots.list_lots(store, status="scrapped")] == ["LOT-1"]
    assert len(lots.list_lots(store, order_code="ORD-1")) == 1
    assert len(lots.list_lots(store, heat_code="H-1")) == 1
    assert lots.list_lots(store, heat_code="H-9") == []


def test_shakeout_needs_poured_mold(store: Store) -> None:
    seed_foundry(store)
    molds.create_mold(store, ACTOR, "M-1", "ORD-1")
    with pytest.raises(ConflictError, match="only poured molds shake out"):
        lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 4)
