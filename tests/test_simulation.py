"""Casting simulation: approval gated on dispositioned findings,
prediction error scored against poured actuals, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import simulation
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _run(store: Store) -> None:
    simulation.create_run(
        store,
        ACTOR,
        "SIM-1",
        "PH-100",
        "GJL250",
        1420,
        250,
        180,
        60,
        software="flowcast",
        mesh_elements=2_400_000,
        run_on="2026-12-20",
    )


def test_prediction_verdict_bands() -> None:
    assert simulation.prediction_verdict(0) == "accurate"
    assert simulation.prediction_verdict(25) == "accurate"
    assert simulation.prediction_verdict(26) == "watch"
    assert simulation.prediction_verdict(100) == "watch"
    assert simulation.prediction_verdict(101) == "inaccurate"


def test_approval_blocked_by_open_findings(foundry: Store) -> None:
    _run(foundry)
    simulation.add_finding(foundry, ACTOR, "SF-1", "SIM-1", "shrinkage", 120, "boss")
    simulation.add_finding(foundry, ACTOR, "SF-2", "SIM-1", "porosity", 40, "web")
    with pytest.raises(ConflictError, match="open findings: SF-1, SF-2"):
        simulation.decide_run(foundry, ACTOR, "SIM-1", "approved")
    simulation.disposition_finding(foundry, ACTOR, "SF-1", "mitigated")
    with pytest.raises(ConflictError, match="open findings: SF-2"):
        simulation.decide_run(foundry, ACTOR, "SIM-1", "approved")
    simulation.disposition_finding(foundry, ACTOR, "SF-2", "accepted")
    approved = simulation.decide_run(foundry, ACTOR, "SIM-1", "approved")
    assert approved["status"] == "approved"
    assert approved["open_findings"] == []
    with pytest.raises(ConflictError, match="decision final"):
        simulation.decide_run(foundry, ACTOR, "SIM-1", "rejected")
    with pytest.raises(ConflictError, match="findings closed"):
        simulation.add_finding(foundry, ACTOR, "SF-3", "SIM-1", "gas", 10)


def test_actual_scores_prediction_error(foundry: Store) -> None:
    _run(foundry)
    result = simulation.record_actual(
        foundry,
        ACTOR,
        "SA-1",
        "SIM-1",
        40,
        90,
        lot_code="LOT-1",
        scrap_quantity=1,
        compared_on="2026-12-22",
    )
    actual = result["actuals"][0]
    assert actual["porosity_error_bp"] == 30
    assert actual["verdict"] == "watch"
    assert result["mean_porosity_error_bp"] == 30
    with pytest.raises(ValidationError, match="scrap quantity"):
        simulation.record_actual(foundry, ACTOR, "SA-2", "SIM-1", 10, 60, scrap_quantity=11)


def test_report_accuracy_by_alloy(foundry: Store) -> None:
    _run(foundry)
    simulation.add_finding(foundry, ACTOR, "SF-1", "SIM-1", "hot_spot", 80, "flange")
    simulation.record_actual(foundry, ACTOR, "SA-1", "SIM-1", 40, 70, compared_on="2026-12-22")
    simulation.record_actual(foundry, ACTOR, "SA-2", "SIM-1", 40, 110, compared_on="2026-12-23")
    report = simulation.simulation_report(foundry)
    assert report["runs"] == 1
    assert report["approved"] == 0
    assert report["blocked_by_open_findings"] == [
        {"code": "SIM-1", "part_number": "PH-100", "open": ["SF-1"]}
    ]
    assert report["accuracy_by_alloy"] == [
        {
            "alloy_code": "GJL250",
            "runs": 1,
            "actuals": 2,
            "mean_porosity_error_bp": 30,
        }
    ]


def test_simulation_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _run(foundry)
    simulation.add_finding(foundry, ACTOR, "SF-1", "SIM-1", "shrinkage", 120, "boss")
    simulation.disposition_finding(foundry, ACTOR, "SF-1", "mitigated")
    simulation.decide_run(foundry, ACTOR, "SIM-1", "approved")
    simulation.record_actual(
        foundry, ACTOR, "SA-1", "SIM-1", 40, 75, lot_code="LOT-1", compared_on="2026-12-22"
    )
    with restored(foundry, tmp_path) as fresh:
        run = simulation.get_run(fresh, "SIM-1")
        assert run["status"] == "approved"
        assert run["findings"][0]["disposition"] == "mitigated"
        assert run["actuals"][0]["verdict"] == "accurate"
        assert run["mean_porosity_error_bp"] == 15
