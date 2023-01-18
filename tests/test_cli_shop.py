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
