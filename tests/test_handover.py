"""Shift handover: acknowledgement before close, items resolved or
carried by name, urgent items surfaced in the report."""

from pathlib import Path

import pytest

from meltmark import handover
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _handover(store: Store, code: str = "SH-1", day: str = "2027-01-05") -> None:
    handover.create_handover(store, ACTOR, code, day, "days", "nights", outgoing_lead="sam")


def test_handover_lifecycle(store: Store) -> None:
    _handover(store)
    handover.add_item(
        store,
        ACTOR,
        "HI-1",
        "SH-1",
        "melting",
        "F1 lining thin",
        severity="urgent",
    )
    handover.add_item(store, ACTOR, "HI-2", "SH-1", "quality", "Gauge check due")
    with pytest.raises(ConflictError, match="never acknowledged"):
        handover.close_handover(store, ACTOR, "SH-1")
    acked = handover.acknowledge_handover(store, ACTOR, "SH-1", "lee")
    assert acked["status"] == "acknowledged"
    assert acked["urgent_open"] == ["HI-1"]
    with pytest.raises(ConflictError, match="still has open items"):
        handover.close_handover(store, ACTOR, "SH-1")
    handover.resolve_item(store, ACTOR, "HI-2", "gauge checked")
    _handover(store, "SH-2", "2027-01-06")
    carried = handover.carry_item(store, ACTOR, "HI-1", "SH-2")
    assert carried["items"][0]["title"] == "F1 lining thin"
    closed = handover.close_handover(store, ACTOR, "SH-1")
    assert closed["status"] == "closed"
    report = handover.handover_report(store, as_of="2027-01-06")
    assert report["urgent_open_items"][0]["handover_code"] == "SH-2"


def test_handover_validation(store: Store) -> None:
    with pytest.raises(ValidationError, match="must differ"):
        handover.create_handover(store, ACTOR, "SH-X", "2027-01-05", "days", "days")
    _handover(store)
    handover.add_item(store, ACTOR, "HI-1", "SH-1", "pouring", "Ladle preheat")
    with pytest.raises(ValidationError, match="own handover"):
        handover.carry_item(store, ACTOR, "HI-1", "SH-1")
    handover.acknowledge_handover(store, ACTOR, "SH-1", "lee")
    handover.resolve_item(store, ACTOR, "HI-1", "preheated")
    with pytest.raises(ConflictError, match="already resolved"):
        handover.resolve_item(store, ACTOR, "HI-1", "again")
    handover.close_handover(store, ACTOR, "SH-1")
    with pytest.raises(ConflictError, match="is closed"):
        handover.add_item(store, ACTOR, "HI-2", "SH-1", "pouring", "late item")


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _handover(foundry)
    handover.add_item(
        foundry,
        ACTOR,
        "HI-1",
        "SH-1",
        "maintenance",
        "Crane limit switch",
        severity="attention",
    )
    handover.acknowledge_handover(foundry, ACTOR, "SH-1", "lee")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        restored = handover.get_handover(fresh, "SH-1")
        assert restored["status"] == "acknowledged"
        assert restored["items"][0]["severity"] == "attention"
        assert restored["open_items"] == ["HI-1"]
    finally:
        fresh.close()
