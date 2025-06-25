"""CLI exit-code contracts for the growth command groups:
negative findings exit 1, clean findings exit 0, and reports
carry the derived totals."""

from pathlib import Path

import pytest

from cliutil import actor_command, run_json


def test_cooling_cli_action_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "cooling.db"
    code, _ = actor_command(
        db,
        capsys,
        "cooling system-create --code CT1 --name Tower --kind tower "
        "--volume-litres 5000 --conductivity-max-us 3000 "
        "--ph-min-milli 7000 --ph-max-milli 9000",
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "cooling test-record --code WT1 --system CT1 --ph-milli 8000 "
        "--conductivity-us 4000 --makeup-conductivity-us 500 "
        "--hardness-mg-l 100 --tested-on 2026-12-20",
    )
    assert code == 1
    assert payload["recorded_test"]["verdict"] == "action_required"
    code, payload = run_json(db, capsys, "cooling", "report", "--as-of", "2026-12-26")
    assert code == 0
    assert payload["systems"] == 1


def test_air_cli_critical_leak_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "air.db"
    code, _ = actor_command(
        db,
        capsys,
        "air compressor-create --code AC1 --name Compressor --kind rotary_screw "
        "--rated-kw-milli 75000 --rated-flow-litres-min 10000 "
        "--header-pressure-deci-kpa 7000 --specific-power-milli 6500",
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "air leak-record --code LK1 --compressor AC1 --location Header "
        "--orifice-milli-mm 3000 --pressure-deci-kpa 7000",
    )
    assert code == 1
    assert payload["severity"] == "critical"
    code, payload = run_json(db, capsys, "air", "report")
    assert code == 0
    assert payload["open_leak_flow_litres_min_milli"] > 0 or payload["open_leaks_unpriced"]


def test_burner_cli_unsafe_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "burner.db"
    code, _ = actor_command(
        db,
        capsys,
        "burner create --code B1 --name Burner --kind premix --rated-kw-milli 500000 "
        "--furnace F1 --oxygen-min-bp 200 --oxygen-max-bp 500 --co-max-ppm 100",
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "burner flue-record --code FR1 --burner B1 --oxygen-bp 300 --co-ppm 250",
    )
    assert code == 1
    assert payload["recorded_reading"]["verdict"] == "unsafe"


def test_quench_cli_action_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "quench.db"
    code, _ = actor_command(
        db,
        capsys,
        "quench tank-create --code QT1 --name Tank --medium oil --volume-litres 2000 "
        "--temp-min-c 40 --temp-max-c 80",
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "quench test-record --code QTEST1 --tank QT1 --temp-c 95",
    )
    assert code == 1
    assert payload["recorded_test"]["verdict"] == "action_required"


def test_blast_cli_profile_fail_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "blast.db"
    code, _ = actor_command(
        db,
        capsys,
        "blast machine-create --code BM1 --name Wheel --kind wheel "
        "--media-kind steel_shot --media-size-milli-mm 1200 "
        "--profile-min-milli-mm 40 --profile-max-milli-mm 90",
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "blast run-record --code BR1 --machine BM1 --part P100 --quantity 100 "
        "--minutes 30 --grade sa2_5 --profile-milli-mm 140",
    )
    assert code == 1
    assert payload["recorded_run"]["verdict"] == "fail"


def test_coil_cli_action_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "coil.db"
    code, _ = actor_command(
        db,
        capsys,
        "coil create --code IC1 --furnace F1 --turns 18 --rated-kw-milli 750000",
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "coil test-record --code CT1 --coil IC1 --insulation-megaohm-milli 200",
    )
    assert code == 1
    assert payload["recorded_test"]["verdict"] == "action_required"


def test_coating_cli_action_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "coating.db"
    code, _ = actor_command(
        db,
        capsys,
        "coating line-create --code CL1 --name Powder --kind powder "
        "--film-min-micron 60 --film-max-micron 90",
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "coating run-record --code CR1 --line CL1 --part P100 --quantity 100 --film-micron 30",
    )
    assert code == 1
    assert payload["recorded_run"]["verdict"] == "action_required"


def test_reclaim_cli_action_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "reclaim.db"
    code, _ = actor_command(
        db,
        capsys,
        "reclaim create --code SR1 --name Thermal --kind thermal --capacity-kg-per-hour 2000",
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "reclaim batch-record --code RB1 --reclaimer SR1 --input-kg 10000 "
        "--output-kg 6000 --loi-bp 50",
    )
    assert code == 1
    assert payload["recorded_batch"]["verdict"] == "action_required"


def test_dispatch_cli_action_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "dispatch.db"
    code, _ = actor_command(
        db, capsys, "dispatch bay-create --code DB1 --name Bay --weight-limit-kg 24000"
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "dispatch loading-record --code LD1 --bay DB1 --vehicle TRK1 "
        "--weight-kg 26000 --restraint pass",
    )
    assert code == 1
    assert payload["recorded_loading"]["verdict"] == "action_required"
    code, payload = run_json(db, capsys, "dispatch", "report")
    assert code == 0
    assert payload["action_loadings"] == 1


def test_pattern_shop_cli_repair_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "pattern.db"
    code, _ = actor_command(
        db, capsys, "pattern-shop rack-create --code PR1 --name Rack --capacity 100"
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "pattern-shop inspect-record --code PI1 --rack PR1 --pattern PAT1 "
        "--condition repair_needed",
    )
    assert code == 1
    assert payload["recorded_inspection"]["condition"] == "repair_needed"
    code, payload = run_json(db, capsys, "pattern-shop", "report")
    assert code == 0
    assert payload["repair_needed"] == [{"rack": "PR1", "pattern": "PAT1"}]


def test_shakeout_cli_action_exit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "shakeout.db"
    code, _ = actor_command(
        db,
        capsys,
        "shakeout line-create --code SO1 --name Shakeout --temp-max-c 400 --cooling-min-minutes 60",
    )
    assert code == 0
    code, payload = actor_command(
        db,
        capsys,
        "shakeout run-record --code SR1 --line SO1 --part P100 --quantity 100 "
        "--temp-c 520 --cooling-minutes 90",
    )
    assert code == 1
    assert payload["recorded_run"]["verdict"] == "action_required"
