import pytest

from meltmark import cores, molds
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _mold(store: Store) -> None:
    seed_foundry(store)
    molds.create_mold(store, ACTOR, "M-1", "ORD-1")


def test_create_cores_exact_quantities(store: Store) -> None:
    _mold(store)
    batch = cores.create_cores(
        store, ACTOR, "CB-2026-1", "M-1", 8, 40_000, 800, "resin", core_box_code="CB-1"
    )
    assert batch["status"] == "made"
    assert batch["core_box_code"] == "CB-1"
    assert batch["total_g"] == 40_800
    assert batch["binder_bp"] == 196  # 800/40800 floored to bp
    assert batch["sand_per_core_g"] == 5_000
    assert batch["sand_remainder_g"] == 0


def test_create_cores_rejections(store: Store) -> None:
    _mold(store)
    with pytest.raises(ValidationError, match="exceeds sand"):
        cores.create_cores(store, ACTOR, "C-1", "M-1", 1, 100, 101, "resin")
    with pytest.raises(ValidationError, match="pattern, not a core box"):
        cores.create_cores(store, ACTOR, "C-1", "M-1", 1, 100, 2, "resin", core_box_code="PAT-1")
    with pytest.raises(ValidationError, match="binder kind"):
        cores.create_cores(store, ACTOR, "C-1", "M-1", 1, 100, 2, "glue")
    with pytest.raises(NotFoundError, match="core batch not found"):
        cores.get_cores(store, "NOPE")
    molds.transition_mold(store, ACTOR, "M-1", "scrapped")
    with pytest.raises(ConflictError, match="prepared molds"):
        cores.create_cores(store, ACTOR, "C-1", "M-1", 1, 100, 2, "resin")


def test_core_status_flow_and_totals(store: Store) -> None:
    _mold(store)
    cores.create_cores(store, ACTOR, "C-1", "M-1", 8, 40_000, 800, "resin")
    cores.create_cores(store, ACTOR, "C-2", "M-1", 4, 20_001, 400, "resin")
    cores.create_cores(store, ACTOR, "C-3", "M-1", 2, 10_000, 200, "oil")
    installed = cores.set_core_status(store, ACTOR, "C-1", "installed")
    assert installed["status"] == "installed"
    with pytest.raises(ConflictError, match="final"):
        cores.set_core_status(store, ACTOR, "C-1", "scrapped")
    cores.set_core_status(store, ACTOR, "C-3", "scrapped")
    totals = cores.mold_core_totals(store, "M-1")
    # Scrapped batch excluded; remainder grams stay visible per batch.
    assert totals == {
        "mold_code": "M-1",
        "batches": 2,
        "cores": 12,
        "sand_g": 60_001,
        "binder_g": 1_200,
    }
    assert cores.get_cores(store, "C-2")["sand_remainder_g"] == 1
    assert [c["code"] for c in cores.list_cores(store, mold_code="M-1")] == ["C-1", "C-2", "C-3"]
    assert [c["code"] for c in cores.list_cores(store, status="made")] == ["C-2"]
