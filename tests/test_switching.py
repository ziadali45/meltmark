"""Switching rules: tighten, recover, reduce, and bundle round-trip."""

from pathlib import Path

from meltmark import inspection_plans, switching
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _record(store: Store, outcomes: str, start: int = 1) -> dict:
    if start == 1:
        inspection_plans.create_plan(store, ACTOR, "IP-1", "PH-100", "GJL250")
    state = {}
    for offset, letter in enumerate(outcomes):
        state = switching.record_outcome(
            store,
            ACTOR,
            f"SW-{start + offset}",
            "IP-1",
            "accepted" if letter == "A" else "rejected",
            recorded_on=f"2027-02-{start + offset:02d}",
        )
    return state


def test_tighten_then_recover(foundry: Store) -> None:
    state = _record(foundry, "RAR")
    assert state["severity"] == "tightened"
    state = _record(foundry, "AAAAA", start=10)
    assert state["severity"] == "normal"
    assert switching.switching_report(foundry)["tightened_plans"] == []


def test_reduce_then_reject_returns_normal(foundry: Store) -> None:
    state = _record(foundry, "A" * 10)
    assert state["severity"] == "reduced"
    state = _record(foundry, "R", start=20)
    assert state["severity"] == "normal"


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _record(foundry, "RR")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        state = switching.switching_state(fresh, "IP-1")
        assert state["severity"] == "tightened"
        assert state["outcomes_recorded"] == 2
    finally:
        fresh.close()
