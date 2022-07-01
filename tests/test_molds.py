import pytest

from meltmark import molds, orders
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def test_create_mold_snapshots_order_and_pattern(store: Store) -> None:
    seed_foundry(store)
    mold = molds.create_mold(store, ACTOR, "M-1", "ORD-1", gating_g=8_000, riser_g=6_000)
    assert mold["status"] == "prepared"
    assert mold["pattern_code"] == "PAT-1"
    assert mold["alloy_code"] == "GJL250"
    assert mold["cavities"] == 4  # from the pattern
    assert mold["casting_total_g"] == 50_000
    assert mold["required_g"] == 64_000
    assert mold["yield_bp"] == 7812  # 50/64 exactly, floored to bp
    assert mold["allowed_transitions"] == ["poured", "scrapped"]


def test_create_mold_explicit_cavities_and_no_allowances(store: Store) -> None:
    seed_foundry(store)
    mold = molds.create_mold(store, ACTOR, "M-2", "ORD-1", cavities=2)
    assert mold["casting_total_g"] == 25_000
    assert mold["required_g"] == 25_000
    assert mold["yield_bp"] == 10_000


def test_create_mold_rejections(store: Store) -> None:
    seed_foundry(store)
    orders.create_order(store, ACTOR, "ORD-2", "ACME", "GJL250", "PH-200", 5, 1_000, 100)
    with pytest.raises(ConflictError, match="confirmed order"):
        molds.create_mold(store, ACTOR, "M-3", "ORD-2")  # still draft
    with pytest.raises(ValidationError, match="core box"):
        molds.create_mold(store, ACTOR, "M-3", "ORD-1", pattern_code="CB-1")
    with pytest.raises(ValidationError, match="gating"):
        molds.create_mold(store, ACTOR, "M-3", "ORD-1", gating_g=-1)
    with pytest.raises(ValidationError, match="cavities"):
        molds.create_mold(store, ACTOR, "M-3", "ORD-1", cavities=0)
    molds.create_mold(store, ACTOR, "M-3", "ORD-1")
    with pytest.raises(ConflictError, match="already exists"):
        molds.create_mold(store, ACTOR, "M-3", "ORD-1")
    with pytest.raises(NotFoundError, match="mold not found"):
        molds.get_mold(store, "NOPE")


def test_list_molds_filters(store: Store) -> None:
    seed_foundry(store)
    molds.create_mold(store, ACTOR, "M-1", "ORD-1")
    molds.create_mold(store, ACTOR, "M-2", "ORD-1", cavities=1)
    assert [m["code"] for m in molds.list_molds(store)] == ["M-1", "M-2"]
    assert [m["code"] for m in molds.list_molds(store, status="prepared")] == ["M-1", "M-2"]
    assert molds.list_molds(store, status="poured") == []
    assert len(molds.list_molds(store, order_code="ORD-1")) == 2
    assert molds.list_molds(store, heat_code="H-1") == []
    with pytest.raises(ValidationError, match="status"):
        molds.list_molds(store, status="melting")
