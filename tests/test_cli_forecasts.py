from pathlib import Path

import pytest

from cliutil import actor_command as _cmd
from cliutil import run_json, seed_furnace


def test_pattern_forecast_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _tool = _cmd(
        db, capsys, "tooling add --code PAT-1 --kind pattern --name Housing --cavities 4"
    )
    assert code == 0
    code, _profile = _cmd(
        db,
        capsys,
        "pattern profile-set PAT-1 --location Rack-A3 "
        "--purchase-cost 100.00 --expected-castings 1000",
    )
    assert code == 0
    code, _usage = _cmd(
        db,
        capsys,
        "pattern usage-record --code TU-1 --tooling PAT-1 --castings 100 --on 2026-01-01",
    )
    assert code == 0
    code, forecast = run_json(db, capsys, "pattern", "forecast", "PAT-1", "--as-of", "2026-01-11")
    assert code == 0
    assert forecast["days_to_exhaustion"] == 90
    assert forecast["projected_exhaustion_on"] == "2026-04-11"
    code, fleet = run_json(
        db, capsys, "pattern", "fleet-forecast", "--as-of", "2026-01-11", "--within-days", "90"
    )
    assert code == 1
    assert fleet["decision_due_count"] == 1
    code, overdue = run_json(db, capsys, "pattern", "overdue-inspections", "--as-of", "2026-01-11")
    assert code == 1
    assert overdue["overdue"][0]["reason"] == "never inspected"
    code, burden = run_json(db, capsys, "pattern", "repair-burden")
    assert code == 0
    assert burden["exceeding_count"] == 0
    assert burden["tools"][0]["repair_burden_bp"] == 0


def test_campaign_forecast_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    seed_furnace(db, capsys)
    code, _campaign = _cmd(
        db,
        capsys,
        "campaign start --code FC-1 --furnace F1 --started-on 2026-12-01 "
        "--heat-limit 10 --min-thickness-mm 40.0 --max-days 365",
    )
    assert code == 0
    code, _reading = _cmd(
        db,
        capsys,
        "campaign lining --code LR-7 --campaign FC-1 --location sidewall "
        "--thickness-mm 91.0 --on 2026-12-01",
    )
    assert code == 0
    code, _reading = _cmd(
        db,
        capsys,
        "campaign lining --code LR-8 --campaign FC-1 --location sidewall "
        "--thickness-mm 81.0 --on 2026-12-11",
    )
    assert code == 0
    code, forecast = run_json(db, capsys, "campaign", "forecast", "FC-1", "--as-of", "2026-12-11")
    assert code == 0
    assert forecast["locations"][0]["days_to_minimum"] == 41
    assert forecast["binding_projection_on"] == "2027-01-21"


def test_spc_drift_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _series = _cmd(
        db,
        capsys,
        "spc series-add --code SPC-R --name Rising --kind hardness --unit HB",
    )
    assert code == 0
    for index, value in enumerate(("0.100", "0.200", "0.300", "0.400"), start=1):
        code, _point = _cmd(
            db,
            capsys,
            f"spc point --code PT-{index} --series SPC-R --value {value} "
            f"--at 2026-12-{index:02d}T08:00:00+00:00",
        )
        assert code == 0
    code, drift = run_json(db, capsys, "spc", "drift", "SPC-R", "--recent", "2")
    assert code == 0
    assert drift["direction"] == "rising"
    assert drift["shift_milli"] == "200.0000"
    code, report = run_json(db, capsys, "spc", "drift-report", "--kind", "hardness")
    assert code == 0
    assert report["series_count"] == 1
    assert report["series"][0]["series_code"] == "SPC-R"


def _closed_count(db: Path, capsys: pytest.CaptureFixture[str], code: str, counted: int) -> None:
    created, _session = _cmd(
        db, capsys, f"count create --code {code} --kind material --scheduled-on 2026-12-06"
    )
    assert created == 0
    recorded, _counted = _cmd(
        db, capsys, f"count record {code} --item ML-1 --counted {counted}", actor="lee"
    )
    assert recorded == 0
    investigated, _finding = _cmd(
        db, capsys, f"count investigate {code} --item ML-1 --finding spillage", actor="lee"
    )
    assert investigated == 0
    accepted, _line = _cmd(db, capsys, f"count accept {code} --item ML-1 --approver pat")
    assert accepted == 0
    closed, _session = _cmd(db, capsys, f"count close {code}")
    assert closed == 0


def test_count_trend_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _lot = _cmd(
        db,
        capsys,
        "material add --code ML-1 --kind pig_iron --supplier NorthYard "
        "--mass-kg 400 --cost-per-kg 0.60",
    )
    assert code == 0
    _closed_count(db, capsys, "CC-1", 398_500)
    _closed_count(db, capsys, "CC-2", 399_000)
    code, trend = run_json(db, capsys, "count", "trend")
    assert code == 0
    assert trend["session_count"] == 2
    assert trend["latest_accuracy_bp"] == 0
    code, offenders = run_json(db, capsys, "count", "offenders")
    assert code == 1
    assert offenders["offenders"][0]["item_code"] == "ML-1"
    assert offenders["offenders"][0]["sessions"] == 2
    code, shrinkage = run_json(db, capsys, "count", "shrinkage")
    assert code == 0
    assert shrinkage["by_item_kind"][0]["direction"] == "shrinkage"
    assert shrinkage["by_item_kind"][0]["net_variance"] == -2_500


def test_core_forecast_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _machine = _cmd(
        db, capsys, "core-shop machine-add --code CM-9 --name ShellLine --kind shell"
    )
    assert code == 0
    code, _batch = _cmd(
        db,
        capsys,
        "core-shop produce --code CP-9 --part PH-200 --good 90 --scrap 10 "
        "--on 2026-12-20 --machine CM-9",
    )
    assert code == 0
    code, cover = run_json(db, capsys, "core-shop", "cover", "--as-of", "2026-12-31")
    assert code == 0
    assert cover["parts"][0]["cover_note"] == "never issued; no rate"
    code, yields = run_json(db, capsys, "core-shop", "yield-by", "--by", "machine")
    assert code == 0
    assert yields["groups"][0]["grp"] == "CM-9"
    assert yields["groups"][0]["yield_bp"] == 9_000
    code, rate = run_json(db, capsys, "core-shop", "pass-rate")
    assert code == 0
    assert rate["checks"] == 0
    assert rate["pass_bp"] is None


def test_sand_forecast_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _batch = _cmd(
        db,
        capsys,
        "sand add --code SAND-9 --name GreenLine --kind green "
        "--moisture-min 3.0 --moisture-max 4.0 --permeability-min 80 "
        "--permeability-max 140 --green-strength-min 90 --green-strength-max 140 "
        "--clay-min 8.0 --clay-max 12.0 --cost-per-kg 0.03",
    )
    assert code == 0
    code, cover = run_json(db, capsys, "sand", "cover", "--as-of", "2026-12-11")
    assert code == 1
    assert cover["batches"][0]["cover_note"] == "no stock on hand"
    assert cover["low_cover_count"] == 1
    code, health = run_json(db, capsys, "sand", "test-health", "--as-of", "2026-12-11")
    assert code == 1
    assert health["batches"][0]["attention_reason"] == "never tested"
    assert health["attention_count"] == 1


def test_quality_health_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, health = run_json(db, capsys, "quality", "health", "--as-of", "2026-12-11")
    assert code == 0
    assert health["as_of"] == "2026-12-11"
    assert health["signal_total"] == 0
    assert health["active_campaigns"] == []
    assert health["top_spc_drift"] is None
    code, _tool = _cmd(
        db, capsys, "tooling add --code PAT-9 --kind pattern --name Spare --cavities 2"
    )
    assert code == 0
    code, health = run_json(db, capsys, "quality", "health", "--as-of", "2026-12-11")
    assert code == 1
    assert health["signals"]["overdue_inspections"] == 1
    assert health["signal_total"] >= 1
