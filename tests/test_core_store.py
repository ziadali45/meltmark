"""Core storage: shelf-life expiry, humidity verdicts, batch
status guards and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import core_store
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _store(store: Store) -> None:
    core_store.register_store(store, ACTOR, "CS-1", "Core store 1")


def test_batch_expires_after_shelf_life(foundry: Store) -> None:
    _store(foundry)
    core_store.store_batch(foundry, ACTOR, "CB-1", "CS-1", "P-100", 400, stored_on="2026-12-01")
    row = core_store.core_store(foundry, "CS-1", "2026-12-10")
    assert row["expired_batches"] == []
    assert row["batches"][0]["expires_on"] == "2026-12-15"
    report = core_store.core_store_report(foundry, "2026-12-20")
    assert report["expired_batches"] == [{"store": "CS-1", "batch": "CB-1"}]


def test_humidity_breach_action(foundry: Store) -> None:
    _store(foundry)
    result = core_store.record_reading(foundry, ACTOR, "CR-1", "CS-1", 7500)
    assert result["recorded_reading"]["verdict"] == "action_required"
    report = core_store.core_store_report(foundry, "2026-12-20")
    assert report["humidity_action"] == ["CS-1"]


def test_issue_batch_terminal(foundry: Store) -> None:
    _store(foundry)
    core_store.store_batch(foundry, ACTOR, "CB-1", "CS-1", "P-100", 400)
    core_store.set_batch_status(foundry, ACTOR, "CB-1", "issued")
    with pytest.raises(ConflictError, match="final"):
        core_store.set_batch_status(foundry, ACTOR, "CB-1", "stored")


def test_closed_store_refuses_batches(foundry: Store) -> None:
    _store(foundry)
    core_store.set_store_status(foundry, ACTOR, "CS-1", "closed")
    with pytest.raises(ConflictError, match="closed"):
        core_store.store_batch(foundry, ACTOR, "CB-1", "CS-1", "P-100", 10)


def test_humidity_out_of_range_refused(foundry: Store) -> None:
    _store(foundry)
    with pytest.raises(ValidationError, match=r"0\.\.10000"):
        core_store.record_reading(foundry, ACTOR, "CR-1", "CS-1", 12000)


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _store(foundry)
    core_store.store_batch(foundry, ACTOR, "CB-1", "CS-1", "P-100", 400, stored_on="2026-12-01")
    core_store.record_reading(foundry, ACTOR, "CR-1", "CS-1", 4500)
    with restored(foundry, tmp_path) as fresh:
        row = core_store.core_store(fresh, "CS-1", "2026-12-10")
        assert row["stored_quantity"] == 400
        assert row["latest_humidity_bp"] == 4500
        assert row["latest_verdict"] == "within"
