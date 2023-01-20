from pathlib import Path

import pytest

from cliutil import actor_command as _cmd
from cliutil import run_json, seed_furnace


def test_campaign_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    seed_furnace(db, capsys)
    code, material = _cmd(
        db,
        capsys,
        "campaign refractory-add --code REF-1 --name Castable --kind castable --cost-per-kg 3.20",
    )
    assert code == 0
    assert material["cost_cents_per_kg"] == 320
    code, campaign = _cmd(
        db,
        capsys,
        "campaign start --code FC-1 --furnace F1 --started-on 2026-12-01 "
        "--heat-limit 50 --min-thickness-mm 40.0",
    )
    assert code == 0
    assert campaign["status"] == "active"
    code, used = _cmd(
        db,
        capsys,
        "campaign use --code RC-1 --campaign FC-1 --material REF-1 "
        "--kind reline --mass-kg 250 --on 2026-12-01",
    )
    assert code == 0
    assert used["refractory_cost_cents"] == 80_000
    code, lining = _cmd(
        db,
        capsys,
        "campaign lining --code LR-1 --campaign FC-1 --location sidewall "
        "--thickness-mm 90.0 --on 2026-12-01",
    )
    assert code == 0
    assert lining["thinnest_tenth_mm"] == 900
    code, criteria = _cmd(db, capsys, "campaign criteria FC-1 --as-of 2026-12-02")
    assert code == 0
    assert criteria["should_end"] is False
    code, power = _cmd(
        db,
        capsys,
        "campaign power --code PR-1 --furnace F1 --kind coil "
        "--at 2026-12-02T08:00:00+00:00 --voltage-v 575",
    )
    assert code == 0
    assert power["voltage_v"] == 575
    code, ended = _cmd(
        db, capsys, "campaign end FC-1 --ended-on 2026-12-03 --reason planned_reline"
    )
    assert code == 0
    assert ended["status"] == "ended"
    assert ended["end_reason"] == "planned_reline"
    code, listed = run_json(db, capsys, "campaign", "list", "--status", "ended")
    assert code == 0
    assert [row["code"] for row in listed["campaigns"]] == ["FC-1"]
    code, by_kind = run_json(db, capsys, "campaign", "refractory-by-kind")
    assert code == 0
    assert by_kind["by_kind"][0]["material_kind"] == "castable"


def test_spc_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, series = _cmd(
        db,
        capsys,
        "spc series-add --code SPC-H --name Hardness --kind hardness "
        "--unit HB --lsl 180 --usl 240 --target 210",
    )
    assert code == 0
    assert series["lsl_milli"] == 180_000
    for index, value in enumerate((205, 210, 215)):
        code, point = _cmd(
            db,
            capsys,
            f"spc point --code SP-{index} --series SPC-H --value {value} "
            f"--at 2026-12-0{index + 1}T08:00:00+00:00",
        )
        assert code == 0
        assert point["points"] == index + 1
    code, stats = run_json(db, capsys, "spc", "stats", "SPC-H")
    assert code == 0
    assert stats["points"] == 3
    assert stats["mean_milli"] == "210000.0000"
    code, chart = run_json(db, capsys, "spc", "chart", "SPC-H")
    assert code == 0
    assert chart["in_control"] is True
    code, capability = run_json(db, capsys, "spc", "capability")
    assert code == 0
    assert capability["series_count"] == 1
    code, retired = _cmd(db, capsys, "spc series-retire SPC-H")
    assert code == 0
    assert retired["status"] == "retired"


def test_count_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _lot = _cmd(
        db,
        capsys,
        "material add --code ML-1 --kind pig_iron --supplier Yard --mass-kg 500 --cost-per-kg 0.55",
    )
    assert code == 0
    code, session = _cmd(
        db, capsys, "count create --code CC-1 --kind material --scheduled-on 2026-12-06"
    )
    assert code == 0
    assert session["lines"][0]["expected_qty"] == 500_000
    code, counted = run_json(
        db,
        capsys,
        "--actor",
        "lee",
        "count",
        "record",
        "CC-1",
        "--item",
        "ML-1",
        "--counted",
        "499000",
    )
    assert code == 0
    assert counted["lines"][0]["status"] == "variance"
    code, investigated = run_json(
        db,
        capsys,
        "--actor",
        "lee",
        "count",
        "investigate",
        "CC-1",
        "--item",
        "ML-1",
        "--finding",
        "spillage",
    )
    assert code == 0
    assert investigated["status"] == "investigating"
    code, adjusted = _cmd(db, capsys, "count adjust CC-1 --item ML-1 --approver pat")
    assert code == 0
    assert adjusted["lines"][0]["status"] == "adjusted"
    code, closed = _cmd(db, capsys, "count close CC-1")
    assert code == 0
    assert closed["status"] == "closed"
    code, accuracy = run_json(db, capsys, "count", "accuracy")
    assert code == 0
    assert accuracy["counted_lines"] == 1
    assert accuracy["accuracy_bp"] == 0


def test_cost_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, standard = _cmd(
        db,
        capsys,
        "cost standard-add --code SC-1 --part PH-100 --material 20.00 "
        "--sand 1.00 --labour 8.00 --energy 4.00 --overhead-pct 10",
    )
    assert code == 0
    assert standard["component_total_cents"] == 3_300
    assert standard["standard_total_cents"] == 3_630
    code, rates = _cmd(
        db, capsys, "cost rates-set --code CR-1 --lab-reading 25.00 --overhead-pct 9"
    )
    assert code == 0
    assert rates["lab_reading_cents"] == 2_500
    code, active = run_json(db, capsys, "cost", "rates")
    assert code == 0
    assert active["code"] == "CR-1"
    code, listed = run_json(db, capsys, "cost", "standard-list", "--part", "PH-100")
    assert code == 0
    assert listed["standard_costs"][0]["code"] == "SC-1"
    code, margin = run_json(db, capsys, "cost", "margin", "--by", "customer")
    assert code == 0
    assert margin["group_count"] == 0
    code, retired = _cmd(db, capsys, "cost standard-retire SC-1")
    assert code == 0
    assert retired["status"] == "retired"
    code, variance = run_json(db, capsys, "cost", "variance")
    assert code == 0
    assert variance["order_count"] == 0
    code, sessions = run_json(db, capsys, "count", "list", "--status", "closed")
    assert code == 0
    assert sessions["sessions"] == []
    code, retired_list = run_json(db, capsys, "cost", "standard-list", "--status", "retired")
    assert code == 0
    assert retired_list["standard_costs"][0]["status"] == "retired"
