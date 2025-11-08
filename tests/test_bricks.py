"""Brick store: drying gate, stock arithmetic, reorder alerts,
bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import bricks
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _batch(store: Store) -> None:
    bricks.receive_batch(store, ACTOR, "BR-1", "high_alumina", 500, reorder_level=100)


def test_undried_issue_refused(foundry: Store) -> None:
    _batch(foundry)
    with pytest.raises(ConflictError, match="no recorded drying"):
        bricks.issue_bricks(foundry, ACTOR, "I-1", "BR-1", 10)
    assert bricks.report(foundry)["undried"] == ["BR-1"]


def test_issue_and_reorder(foundry: Store) -> None:
    _batch(foundry)
    bricks.dry_batch(foundry, ACTOR, "BR-1", dried_on="2026-12-20")
    row = bricks.issue_bricks(foundry, ACTOR, "I-1", "BR-1", 450, job_code="RELINE-1")
    assert row["stock"] == 50
    assert bricks.report(foundry)["below_reorder"][0]["code"] == "BR-1"


def test_bricks_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _batch(foundry)
    bricks.dry_batch(foundry, ACTOR, "BR-1", dried_on="2026-12-20")
    bricks.issue_bricks(foundry, ACTOR, "I-1", "BR-1", 450)
    with restored(foundry, tmp_path) as fresh:
        assert bricks.get_batch(fresh, "BR-1")["stock"] == 50
