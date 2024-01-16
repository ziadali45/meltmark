"""Scrap/rework Pareto: exact share and cumulative basis points, the
vital-few line, grouping validation and trend share movement."""

import pytest

from meltmark import pareto, route
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_lot


def _scrapped(store: Store) -> None:
    seed_lot(store)
    route.scrap_from_lot(store, ACTOR, "LOT-1", 2, "porosity")
    route.scrap_from_lot(store, ACTOR, "LOT-1", 1, "crack")


def test_scrap_pareto_shares_and_vital_few(store: Store) -> None:
    _scrapped(store)
    report = pareto.scrap_pareto(store)
    assert report["total_castings"] == 3
    first, second = report["rows"]
    assert first["bucket"] == "porosity"
    assert first["share_bp"] == 6666
    assert first["cumulative_bp"] == 6666
    assert first["vital_few"] is True
    assert second["bucket"] == "crack"
    assert second["share_bp"] == 3333
    assert second["cumulative_bp"] == 9999
    assert second["vital_few"] is True
    assert report["vital_few"] == ["porosity", "crack"]
    assert report["total_scrap_g"] == 3 * 12_500


def test_scrap_pareto_groupings(store: Store) -> None:
    _scrapped(store)
    by_alloy = pareto.scrap_pareto(store, "alloy")
    assert by_alloy["rows"][0]["bucket"] == "GJL250"
    assert by_alloy["rows"][0]["share_bp"] == 10_000
    by_customer = pareto.scrap_pareto(store, "customer")
    assert by_customer["rows"][0]["bucket"] == "ACME"
    with pytest.raises(ValidationError, match="group scrap pareto"):
        pareto.scrap_pareto(store, "furnace")


def test_scrap_pareto_empty(store: Store) -> None:
    report = pareto.scrap_pareto(store)
    assert report["total_castings"] == 0
    assert report["rows"] == []
    assert report["vital_few"] == []


def test_rework_pareto_by_minutes(store: Store) -> None:
    seed_lot(store)
    for step in ("cut_off", "grinding", "heat_treatment"):
        route.start_step(store, ACTOR, "LOT-1", step)
        route.complete_step(store, ACTOR, "LOT-1", step, duration_minutes=30)
    route.rework_lot(store, ACTOR, "LOT-1", "grinding", "surface")
    route.start_step(store, ACTOR, "LOT-1", "grinding")
    route.complete_step(store, ACTOR, "LOT-1", "grinding", duration_minutes=45)
    report = pareto.rework_pareto(store)
    assert report["rows"][0]["bucket"] == "grinding"
    assert report["rows"][0]["minutes"] == 45
    assert report["total_minutes"] == 45
    by_reason = pareto.rework_pareto(store, "reason")
    assert by_reason["rows"][0]["bucket"] == "unspecified"
    with pytest.raises(ValidationError, match="group rework pareto"):
        pareto.rework_pareto(store, "alloy")


def test_scrap_trend_movement(store: Store) -> None:
    _scrapped(store)
    trend = pareto.scrap_trend(store, months=6)
    assert len(trend["periods"]) == 1
    reasons = {row["reason_code"] for row in trend["movement"]}
    assert reasons == {"porosity", "crack"}
    with pytest.raises(ValidationError, match="months"):
        pareto.scrap_trend(store, months=1)
