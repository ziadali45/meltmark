"""Grinding wheels: mounting needs a passing ring test,
failure quarantines, dressing wears toward discard."""

from pathlib import Path

import pytest

from meltmark import grinding
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _wheel(store: Store) -> None:
    grinding.create_wheel(store, ACTOR, "GW-1", "straight", 300, discard_mm=200, max_rpm=2400)


def test_mount_needs_ring_pass(foundry: Store) -> None:
    _wheel(foundry)
    with pytest.raises(ConflictError, match="no passing ring test"):
        grinding.mount(foundry, ACTOR, "M-1", "GW-1", "GR-1")
    grinding.ring_test(foundry, ACTOR, "RT-1", "GW-1", "pass")
    assert grinding.mount(foundry, ACTOR, "M-1", "GW-1", "GR-1")["status"] == "mounted"


def test_ring_failure_quarantines(foundry: Store) -> None:
    _wheel(foundry)
    wheel = grinding.ring_test(foundry, ACTOR, "RT-1", "GW-1", "fail")
    assert wheel["status"] == "quarantined"
    assert grinding.report(foundry)["quarantined"] == ["GW-1"]


def test_dress_toward_discard(foundry: Store) -> None:
    _wheel(foundry)
    wheel = grinding.dress(foundry, ACTOR, "DR-1", "GW-1", 205)
    assert wheel["wear_left_mm"] == 5
    assert grinding.report(foundry)["near_discard"][0]["code"] == "GW-1"


def test_grinding_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _wheel(foundry)
    grinding.ring_test(foundry, ACTOR, "RT-1", "GW-1", "pass")
    grinding.mount(foundry, ACTOR, "M-1", "GW-1", "GR-1")
    with restored(foundry, tmp_path) as fresh:
        wheel = grinding.get_wheel(fresh, "GW-1")
        assert wheel["status"] == "mounted"
        assert wheel["ring_verdict"] == "pass"
