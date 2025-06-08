"""Dispatch yard: weight/restraint verdicts, closed-bay guards
and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import dispatch
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _bay(store: Store) -> None:
    dispatch.register_bay(store, ACTOR, "DB-1", "Bay 1", 24000)


def test_loading_within_limit(foundry: Store) -> None:
    _bay(foundry)
    result = dispatch.record_loading(
        foundry, ACTOR, "LD-1", "DB-1", "TRK-1", 18000, "pass", quantity=400
    )
    assert result["recorded_loading"]["verdict"] == "within"
    assert result["loaded_weight_kg"] == 18000


def test_overweight_action(foundry: Store) -> None:
    _bay(foundry)
    result = dispatch.record_loading(foundry, ACTOR, "LD-1", "DB-1", "TRK-1", 26000, "pass")
    assert result["recorded_loading"]["flags"] == ["weight_limit"]


def test_failed_restraint_action(foundry: Store) -> None:
    _bay(foundry)
    result = dispatch.record_loading(foundry, ACTOR, "LD-1", "DB-1", "TRK-1", 18000, "fail")
    assert result["recorded_loading"]["flags"] == ["restraint"]
    report = dispatch.dispatch_report(foundry)
    assert report["action_loadings"] == 1


def test_closed_bay_refuses_loadings(foundry: Store) -> None:
    _bay(foundry)
    dispatch.set_bay_status(foundry, ACTOR, "DB-1", "closed")
    with pytest.raises(ConflictError, match="closed"):
        dispatch.record_loading(foundry, ACTOR, "LD-1", "DB-1", "TRK-1", 1000, "pass")


def test_failed_bay_check_reported(foundry: Store) -> None:
    _bay(foundry)
    dispatch.record_bay_check(foundry, ACTOR, "BC-1", "DB-1", "fail")
    report = dispatch.dispatch_report(foundry)
    assert report["failed_checks"] == ["DB-1"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _bay(foundry)
    dispatch.record_loading(foundry, ACTOR, "LD-1", "DB-1", "TRK-1", 18000, "pass", quantity=400)
    dispatch.record_bay_check(foundry, ACTOR, "BC-1", "DB-1", "pass")
    with restored(foundry, tmp_path) as fresh:
        row = dispatch.bay(fresh, "DB-1")
        assert row["loaded_weight_kg"] == 18000
        assert row["loaded_quantity"] == 400
        assert row["latest_check_result"] == "pass"
        assert row["loadings"][0]["verdict"] == "within"
