import pytest

from meltmark import alloys, heats, molds, orders
from meltmark.errors import ConflictError, NotFoundError, TransitionError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_create_mold_snapshots_order_and_pattern(foundry: Store) -> None:
    mold = molds.create_mold(foundry, ACTOR, "M-1", "ORD-1", gating_g=8_000, riser_g=6_000)
    assert mold["status"] == "prepared"
    assert mold["pattern_code"] == "PAT-1"
    assert mold["alloy_code"] == "GJL250"
    assert mold["cavities"] == 4  # from the pattern
    assert mold["casting_total_g"] == 50_000
    assert mold["required_g"] == 64_000
    assert mold["yield_bp"] == 7812  # 50/64 exactly, floored to bp
    assert mold["allowed_transitions"] == ["poured", "scrapped"]


def test_create_mold_explicit_cavities_and_no_allowances(foundry: Store) -> None:
    mold = molds.create_mold(foundry, ACTOR, "M-2", "ORD-1", cavities=2)
    assert mold["casting_total_g"] == 25_000
    assert mold["required_g"] == 25_000
    assert mold["yield_bp"] == 10_000


def test_create_mold_rejections(foundry: Store) -> None:
    orders.create_order(foundry, ACTOR, "ORD-2", "ACME", "GJL250", "PH-200", 5, 1_000, 100)
    with pytest.raises(ConflictError, match="confirmed order"):
        molds.create_mold(foundry, ACTOR, "M-3", "ORD-2")  # still draft
    with pytest.raises(ValidationError, match="core box"):
        molds.create_mold(foundry, ACTOR, "M-3", "ORD-1", pattern_code="CB-1")
    with pytest.raises(ValidationError, match="gating"):
        molds.create_mold(foundry, ACTOR, "M-3", "ORD-1", gating_g=-1)
    with pytest.raises(ValidationError, match="cavities"):
        molds.create_mold(foundry, ACTOR, "M-3", "ORD-1", cavities=0)
    molds.create_mold(foundry, ACTOR, "M-3", "ORD-1")
    with pytest.raises(ConflictError, match="already exists"):
        molds.create_mold(foundry, ACTOR, "M-3", "ORD-1")
    with pytest.raises(NotFoundError, match="mold not found"):
        molds.get_mold(foundry, "NOPE")


def test_list_molds_filters(foundry: Store) -> None:
    molds.create_mold(foundry, ACTOR, "M-1", "ORD-1")
    molds.create_mold(foundry, ACTOR, "M-2", "ORD-1", cavities=1)
    assert [m["code"] for m in molds.list_molds(foundry)] == ["M-1", "M-2"]
    assert [m["code"] for m in molds.list_molds(foundry, status="prepared")] == ["M-1", "M-2"]
    assert molds.list_molds(foundry, status="poured") == []
    assert len(molds.list_molds(foundry, order_code="ORD-1")) == 2
    assert molds.list_molds(foundry, heat_code="H-1") == []
    with pytest.raises(ValidationError, match="status"):
        molds.list_molds(foundry, status="melting")


def test_allocate_mold_against_heat_charge(foundry: Store) -> None:
    # Heat H-1 charge is 800 kg.
    molds.create_mold(foundry, ACTOR, "M-1", "ORD-1", gating_g=8_000, riser_g=6_000)
    mold = molds.allocate_mold(foundry, ACTOR, "M-1", "H-1")
    assert mold["heat_code"] == "H-1"
    heat = heats.get_heat(foundry, "H-1")
    assert molds.allocated_g(foundry, heat["id"]) == 64_000
    with pytest.raises(ConflictError, match="already allocated"):
        molds.allocate_mold(foundry, ACTOR, "M-1", "H-1")
    released = molds.deallocate_mold(foundry, ACTOR, "M-1")
    assert released["heat_code"] is None
    assert molds.allocated_g(foundry, heat["id"]) == 0
    with pytest.raises(ConflictError, match="not allocated"):
        molds.deallocate_mold(foundry, ACTOR, "M-1")


def test_allocate_mold_capacity_and_alloy_checks(foundry: Store) -> None:
    # 13 molds of 64 kg = 832 kg > 800 kg charge; the 13th must fail.
    for n in range(1, 14):
        molds.create_mold(foundry, ACTOR, f"M-{n}", "ORD-1", gating_g=8_000, riser_g=6_000)
    for n in range(1, 13):
        molds.allocate_mold(foundry, ACTOR, f"M-{n}", "H-1")
    with pytest.raises(ConflictError, match="cannot cover"):
        molds.allocate_mold(foundry, ACTOR, "M-13", "H-1")
    alloys.create_alloy(foundry, ACTOR, "EN-GJS", "Ductile iron", "iron")
    heats.create_heat(foundry, ACTOR, "H-2", "F1", "EN-GJS")
    heats.add_charge(foundry, ACTOR, "H-2", "ingot", "Ingot", 500_000)
    with pytest.raises(ConflictError, match="alloy"):
        molds.allocate_mold(foundry, ACTOR, "M-13", "H-2")


def test_mold_state_machine(melted: Store) -> None:
    molds.create_mold(melted, ACTOR, "M-1", "ORD-1")
    with pytest.raises(ConflictError, match="no heat allocation"):
        molds.transition_mold(melted, ACTOR, "M-1", "poured", poured_g=50_000)
    with pytest.raises(TransitionError, match="cannot go prepared -> shakeout"):
        molds.transition_mold(melted, ACTOR, "M-1", "shakeout")
    molds.allocate_mold(melted, ACTOR, "M-1", "H-1")
    with pytest.raises(ValidationError, match="poured mass"):
        molds.transition_mold(melted, ACTOR, "M-1", "poured")
    poured = molds.transition_mold(melted, ACTOR, "M-1", "poured", poured_g=51_250)
    assert poured["poured_g"] == 51_250
    assert poured["poured_at"] is not None
    shaken = molds.transition_mold(melted, ACTOR, "M-1", "shakeout")
    assert shaken["shakeout_at"] is not None
    closed = molds.transition_mold(melted, ACTOR, "M-1", "closed")
    assert closed["allowed_transitions"] == []
    with pytest.raises(TransitionError, match="terminal"):
        molds.transition_mold(melted, ACTOR, "M-1", "scrapped")


def test_scrapped_mold_releases_allocation(foundry: Store) -> None:
    molds.create_mold(foundry, ACTOR, "M-1", "ORD-1")
    molds.allocate_mold(foundry, ACTOR, "M-1", "H-1")
    molds.transition_mold(foundry, ACTOR, "M-1", "scrapped")
    heat = heats.get_heat(foundry, "H-1")
    assert molds.allocated_g(foundry, heat["id"]) == 0
