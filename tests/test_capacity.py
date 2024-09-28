"""Capacity simulation: required minutes from routings against
calendar availability, bottleneck named, unrouted demand honest."""

from pathlib import Path

import pytest

from meltmark import capacity
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _setup(store: Store) -> None:
    capacity.set_resource(store, ACTOR, "RES-MELT", "melting", 16, 5, efficiency_bp=8_000)
    capacity.set_resource(store, ACTOR, "RES-FIN", "finishing", 8, 5)
    capacity.set_routing(store, ACTOR, "RT-1", "PH-100", "melting", 30, setup_minutes=60)
    capacity.set_routing(store, ACTOR, "RT-2", "PH-100", "finishing", 45)


def test_evaluate_names_bottleneck(foundry: Store) -> None:
    _setup(foundry)
    capacity.create_scenario(foundry, ACTOR, "SC-1", "March plan", 28)
    capacity.add_demand(foundry, ACTOR, "D-1", "SC-1", "PH-100", 100, "2027-03-31")
    result = capacity.evaluate_scenario(foundry, ACTOR, "SC-1", as_of="2027-03-01")
    # 20 working days: melting 20*16*60*0.8 = 15360 available,
    # required 100*30+60 = 3060. Finishing 20*8*60 = 9600, req 4500.
    by_kind = {e["resource_kind"]: e for e in result["evaluations"]}
    assert by_kind["melting"]["available_minutes"] == 15_360
    assert by_kind["melting"]["required_minutes"] == 3_060
    assert by_kind["finishing"]["utilisation_bp"] == 4_687
    assert result["bottleneck"] == "finishing"
    assert result["feasible"] is True
    assert result["status"] == "evaluated"


def test_overload_and_unrouted(foundry: Store) -> None:
    _setup(foundry)
    capacity.create_scenario(foundry, ACTOR, "SC-1", "Surge", 7)
    capacity.add_demand(foundry, ACTOR, "D-1", "SC-1", "PH-100", 500)
    capacity.add_demand(foundry, ACTOR, "D-2", "SC-1", "XX-9", 10)
    result = capacity.evaluate_scenario(foundry, ACTOR, "SC-1", as_of="2027-03-01")
    assert result["feasible"] is False
    assert result["unrouted_parts"] == ["XX-9"]
    assert result["overload_minutes"] > 0


def test_clone_scales_demand(foundry: Store) -> None:
    _setup(foundry)
    capacity.create_scenario(foundry, ACTOR, "SC-1", "Base", 28)
    capacity.add_demand(foundry, ACTOR, "D-1", "SC-1", "PH-100", 100)
    cloned = capacity.clone_scenario(foundry, ACTOR, "SC-1", "SC-2", scale_bp=15_000)
    assert cloned["demands"][0]["quantity"] == 150
    assert cloned["status"] == "draft"


def test_archive_blocks_evaluation(foundry: Store) -> None:
    _setup(foundry)
    capacity.create_scenario(foundry, ACTOR, "SC-1", "Old", 28)
    capacity.archive_scenario(foundry, ACTOR, "SC-1")
    with pytest.raises(ConflictError, match="archived"):
        capacity.evaluate_scenario(foundry, ACTOR, "SC-1")
    with pytest.raises(ValidationError):
        capacity.set_resource(foundry, ACTOR, "RES-X", "melting", 25, 5)


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _setup(foundry)
    capacity.create_scenario(foundry, ACTOR, "SC-1", "March plan", 28)
    capacity.add_demand(foundry, ACTOR, "D-1", "SC-1", "PH-100", 100)
    capacity.evaluate_scenario(foundry, ACTOR, "SC-1", as_of="2027-03-01")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        scenario = capacity.get_scenario(fresh, "SC-1")
        assert scenario["status"] == "evaluated"
        assert len(scenario["evaluations"]) == 2
    finally:
        fresh.close()


def test_list_scenarios_batches_demands_and_evaluations(foundry: Store) -> None:
    _setup(foundry)
    capacity.create_scenario(foundry, ACTOR, "SC-1", "March plan", 28)
    capacity.add_demand(foundry, ACTOR, "D-1", "SC-1", "PH-100", 100, "2027-03-31")
    capacity.evaluate_scenario(foundry, ACTOR, "SC-1", as_of="2027-03-01")
    capacity.create_scenario(foundry, ACTOR, "SC-2", "Empty plan", 28)
    scenarios = {s["code"]: s for s in capacity.list_scenarios(foundry)}
    assert [d["code"] for d in scenarios["SC-1"]["demands"]] == ["D-1"]
    assert scenarios["SC-1"]["evaluations"][0]["resource_kind"] == "finishing"
    assert scenarios["SC-2"]["demands"] == []
    assert scenarios["SC-2"]["evaluations"] == []
    evaluated = capacity.list_scenarios(foundry, status="evaluated")
    assert [s["code"] for s in evaluated] == ["SC-1"]
