import pytest

from meltmark import pattern_shop, tooling, tooling_forecast, tooling_life
from meltmark.errors import ValidationError
from meltmark.store import Store


def _tools(store: Store) -> None:
    tooling.create_tooling(store, "sam", "PAT-1", "pattern", "Housing pattern", cavities=4)
    tooling.create_tooling(store, "sam", "CB-1", "core_box", "Housing core box", cavities=2)
    pattern_shop.set_profile(
        store,
        "sam",
        "PAT-1",
        storage_location="Rack A3",
        purchase_cost_cents=10_000,
        expected_castings=1_000,
        acquired_on="2025-12-20",
    )


def test_forecast_projects_exhaustion_at_recorded_rate(store: Store) -> None:
    _tools(store)
    tooling_life.record_usage(store, "sam", "TU-1", "PAT-1", 100, "2026-01-01")
    result = tooling_forecast.forecast(store, "PAT-1", "2026-01-11")
    assert result["castings_made"] == 100
    assert result["life_remaining_castings"] == 900
    assert result["life_used_bp"] == 1_000
    assert result["span_days"] == 10
    assert result["castings_per_day_milli"] == 10_000
    assert result["days_to_exhaustion"] == 90
    assert result["projected_exhaustion_on"] == "2026-04-11"
    assert result["forecast"] == "projected at recorded rate"
    assert "recorded usage only" in result["rate_basis"]


def test_forecast_states_when_it_cannot_project(store: Store) -> None:
    _tools(store)
    no_usage = tooling_forecast.forecast(store, "PAT-1", "2026-01-11")
    assert no_usage["forecast"] == "no recorded usage to rate"
    assert no_usage["projected_exhaustion_on"] is None
    no_life = tooling_forecast.forecast(store, "CB-1", "2026-01-11")
    assert no_life["forecast"] == "no expected castings declared"
    tooling_life.record_usage(store, "sam", "TU-1", "PAT-1", 1_000, "2026-01-01")
    spent = tooling_forecast.forecast(store, "PAT-1", "2026-01-11")
    assert spent["forecast"] == "expected life reached"
    assert spent["life_remaining_castings"] == 0
    with pytest.raises(ValidationError, match="as of"):
        tooling_forecast.forecast(store, "PAT-1", "11/01/2026")


def test_fleet_forecast_flags_decision_horizon(store: Store) -> None:
    _tools(store)
    tooling_life.record_usage(store, "sam", "TU-1", "PAT-1", 100, "2026-01-01")
    fleet = tooling_forecast.fleet_forecast(store, "2026-01-11", within_days=90)
    assert [tool["tooling_code"] for tool in fleet["tools"]] == ["PAT-1"]
    assert fleet["tools"][0]["decision_due"] is True
    assert fleet["decision_due_count"] == 1
    relaxed = tooling_forecast.fleet_forecast(store, "2026-01-11", within_days=30)
    assert relaxed["tools"][0]["decision_due"] is False
    assert relaxed["decision_due_count"] == 0
    with pytest.raises(ValidationError, match="within days"):
        tooling_forecast.fleet_forecast(store, "2026-01-11", within_days=-1)


def test_overdue_inspections_never_and_past_due(store: Store) -> None:
    _tools(store)
    pattern_shop.record_inspection(
        store,
        "sam",
        "TI-7",
        "PAT-1",
        "dimensional",
        "pass",
        "2026-01-01",
        inspector="lee",
        next_due_on="2026-02-01",
    )
    result = tooling_forecast.overdue_inspections(store, "2026-02-11")
    by_code = {row["tooling_code"]: row for row in result["overdue"]}
    assert result["overdue_count"] == 2
    assert by_code["PAT-1"]["reason"] == "next inspection date passed"
    assert by_code["PAT-1"]["days_overdue"] == 10
    assert by_code["CB-1"]["reason"] == "never inspected"
    assert by_code["CB-1"]["days_overdue"] is None
    early = tooling_forecast.overdue_inspections(store, "2026-01-15")
    assert [row["tooling_code"] for row in early["overdue"]] == ["CB-1"]


def test_repair_burden_against_purchase_price(store: Store) -> None:
    _tools(store)
    pattern_shop.open_repair(
        store, "sam", "TR-1", "PAT-1", "rebuild worn gate", "2026-01-05", cost_cents=9_000
    )
    pattern_shop.finish_repair(store, "sam", "TR-1", "2026-01-09", final_cost_cents=12_000)
    result = tooling_forecast.repair_burden(store)
    assert result["exceeding_count"] == 1
    worst = result["tools"][0]
    assert worst["tooling_code"] == "PAT-1"
    assert worst["purchase_cost_cents"] == 10_000
    assert worst["repair_cost_cents"] == 12_000
    assert worst["completed_repairs"] == 1
    assert worst["repair_burden_bp"] == 12_000
    assert worst["repairs_exceed_purchase"] is True
    other = result["tools"][1]
    assert other["tooling_code"] == "CB-1"
    assert other["repair_burden_bp"] is None
    assert other["repairs_exceed_purchase"] is False


def test_fleet_forecast_aggregates_every_tool(store: Store) -> None:
    _tools(store)
    pattern_shop.set_profile(store, "sam", "CB-1", expected_castings=500)
    tooling_life.record_usage(store, "sam", "TU-1", "PAT-1", 100, "2026-01-01")
    tooling_life.record_usage(store, "sam", "TU-2", "PAT-1", 50, "2026-01-06")
    fleet = tooling_forecast.fleet_forecast(store, "2026-01-11", within_days=365)
    tools = {tool["tooling_code"]: tool for tool in fleet["tools"]}
    assert tools["PAT-1"]["castings_made"] == 150
    assert tools["PAT-1"]["recorded_castings"] == 150
    assert tools["PAT-1"]["first_used_on"] == "2026-01-01"
    assert tools["PAT-1"]["last_used_on"] == "2026-01-06"
    assert tools["CB-1"]["castings_made"] == 0
    assert tools["CB-1"]["forecast"] == "no recorded usage to rate"
    assert fleet["tools"][-1]["tooling_code"] == "CB-1"
