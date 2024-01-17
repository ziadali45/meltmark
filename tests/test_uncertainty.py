"""Uncertainty budgets: exact variance addition, expanded uncertainty,
TUR adequacy, one component per source, report gaps, bundle trip."""

from pathlib import Path

import pytest

from meltmark import calibration, uncertainty
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from meltmark.uncertainty_eval import evaluate
from seed import ACTOR, bundle_round_trip


def _instrument(store: Store, tolerance_milli: int = 10_000) -> None:
    calibration.register_instrument(
        store,
        ACTOR,
        "PYRO-1",
        "Immersion pyrometer",
        "pyrometer",
        tolerance_milli,
        90,
        unit="degC",
        last_calibrated_on="2027-01-01",
    )


def _budget(store: Store) -> None:
    uncertainty.create_budget(store, ACTOR, "UB-1", "PYRO-1", "melt temperature", "2027-01-15")
    # normal k=2: variance 2000^2/4 = 1,000,000
    uncertainty.add_component(
        store, ACTOR, "UB-1-REF", "UB-1", "reference_standard", "normal", 2000, basis="certificate"
    )
    # rectangular: variance 1732^2/3 = 999,941 (approx 1,000,000)
    uncertainty.add_component(
        store, ACTOR, "UB-1-REP", "UB-1", "repeatability", "rectangular", 1732
    )


def test_evaluation_arithmetic(store: Store) -> None:
    _instrument(store)
    _budget(store)
    budget = uncertainty.get_budget(store, "UB-1")
    # sqrt(1,000,000 + 999,941) = 1414.2 -> 1414 milli
    assert budget["combined_standard_milli"] == 1414
    assert budget["expanded_milli"] == 2828
    assert budget["tur_bp"] == 10_000 * 10_000 // 2828
    assert budget["adequate"] is False  # TUR about 3.5:1, under 4:1
    shares = {c["source"]: c["variance_share_bp"] for c in budget["contributions"]}
    assert shares["reference_standard"] == 5000
    assert shares["repeatability"] == 4999


def test_adequate_budget(store: Store) -> None:
    _instrument(store, tolerance_milli=20_000)
    _budget(store)
    budget = uncertainty.get_budget(store, "UB-1")
    assert budget["tur_bp"] is not None and budget["tur_bp"] >= 40_000
    assert budget["adequate"] is True


def test_component_rules(store: Store) -> None:
    _instrument(store)
    uncertainty.create_budget(store, ACTOR, "UB-1", "PYRO-1", "temperature", "2027-01-15")
    uncertainty.add_component(store, ACTOR, "C-1", "UB-1", "drift", "triangular", 600)
    with pytest.raises(ConflictError, match="already has a drift"):
        uncertainty.add_component(store, ACTOR, "C-2", "UB-1", "drift", "normal", 100)
    with pytest.raises(ValidationError, match="half width"):
        uncertainty.add_component(store, ACTOR, "C-3", "UB-1", "operator", "normal", 0)
    with pytest.raises(ValidationError, match="coverage factor"):
        uncertainty.create_budget(
            store, ACTOR, "UB-2", "PYRO-1", "temperature", "2027-01-15", coverage_k=9
        )


def test_evaluate_empty_budget() -> None:
    result = evaluate({"coverage_k": 2, "tolerance_milli": 5000}, [])
    assert result["combined_standard_milli"] == 0
    assert result["expanded_milli"] == 0
    assert result["tur_bp"] is None
    assert result["adequate"] is False


def test_report_gaps_and_latest(store: Store) -> None:
    _instrument(store)
    calibration.register_instrument(
        store, ACTOR, "SCALE-1", "Charge scale", "scale", 5000, 180, unit="kg"
    )
    report = uncertainty.uncertainty_report(store)
    assert {row["code"] for row in report["without_budget"]} == {"PYRO-1", "SCALE-1"}
    _budget(store)
    report = uncertainty.uncertainty_report(store)
    assert report["instruments_judged"] == 1
    assert [row["instrument_code"] for row in report["inadequate"]] == ["PYRO-1"]
    assert [row["code"] for row in report["without_budget"]] == ["SCALE-1"]


def test_bundle_round_trip(store: Store, tmp_path: Path) -> None:
    _instrument(store)
    _budget(store)
    fresh = bundle_round_trip(store, tmp_path)
    try:
        restored = uncertainty.get_budget(fresh, "UB-1")
        assert restored["instrument_code"] == "PYRO-1"
        assert restored["expanded_milli"] == 2828
        assert len(restored["components"]) == 2
    finally:
        fresh.close()
