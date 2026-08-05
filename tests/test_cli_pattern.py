import argparse
from pathlib import Path

import pytest

from cliutil import actor_command as _cmd
from cliutil import run_json
from meltmark import cli_pattern
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store


def _seed_tooling(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _payload = _cmd(
        db, capsys, "tooling add --code PAT-1 --kind pattern --name Housing --cavities 4"
    )
    assert code == 0


def test_pattern_profile_and_inspection_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _seed_tooling(db, capsys)
    code, profile = _cmd(
        db,
        capsys,
        "pattern profile-set PAT-1 --location Rack-A3 "
        "--purchase-cost 1000.00 --expected-castings 4000",
    )
    assert code == 0
    assert profile["storage_location"] == "Rack-A3"
    assert profile["profile"]["purchase_cost_cents"] == 100_000
    code, locations = run_json(db, capsys, "pattern", "locations")
    assert code == 0
    assert locations["tooling"][0]["storage_location"] == "Rack-A3"
    code, due = run_json(db, capsys, "pattern", "due", "--as-of", "2026-12-20")
    assert code == 1
    assert due["due"][0]["tooling_code"] == "PAT-1"
    code, inspection = _cmd(
        db,
        capsys,
        "pattern inspect --code TI-1 --tooling PAT-1 --kind visual "
        "--result pass --on 2026-12-20 --next-due-on 2027-03-20",
    )
    assert code == 0
    assert inspection["result"] == "pass"
    code, due_after = run_json(db, capsys, "pattern", "due", "--as-of", "2026-12-20")
    assert code == 0
    assert due_after["due"] == []


def test_pattern_repair_dimension_usage_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _seed_tooling(db, capsys)
    code, repair = _cmd(
        db,
        capsys,
        "pattern repair-open --code TR-1 --tooling PAT-1 "
        "--description gate-repair --started-on 2026-12-05 --cost 400.00",
    )
    assert code == 0
    assert repair["tooling_status"] == "maintenance"
    code, finished = _cmd(
        db, capsys, "pattern repair-finish TR-1 --completed-on 2026-12-09 --final-cost 455.00"
    )
    assert code == 0
    assert finished["cost_cents"] == 45_500
    code, _defined = _cmd(
        db,
        capsys,
        "pattern dimension-define PAT-1 --name bore --nominal-mm 50.000 --tolerance-mm 0.100",
    )
    assert code == 0
    code, measured = _cmd(
        db,
        capsys,
        "pattern dimension-measure --code DR-1 --tooling PAT-1 --name bore "
        "--measured-mm 50.250 --on 2026-12-10",
    )
    assert code == 1
    assert measured["verdict"] == "fail"
    code, usage = _cmd(
        db,
        capsys,
        "pattern usage-record --code TU-1 --tooling PAT-1 --castings 120 --on 2026-12-11",
    )
    assert code == 0
    assert usage["total_castings"] == 120
    code, retired = _cmd(db, capsys, "pattern retire PAT-1 --reason superseded")
    assert code == 0
    assert retired["status"] == "retired"


def test_pattern_reports_and_lists_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _seed_tooling(db, capsys)
    code, _profile = _cmd(
        db,
        capsys,
        "pattern profile-set PAT-1 --location Rack-A3 "
        "--purchase-cost 1000.00 --expected-castings 4000",
    )
    assert code == 0
    code, profile = run_json(db, capsys, "pattern", "profile", "PAT-1")
    assert code == 0
    assert profile["code"] == "PAT-1"
    code, _defined = _cmd(
        db,
        capsys,
        "pattern dimension-define PAT-1 --name bore --nominal-mm 50.000 --tolerance-mm 0.100",
    )
    assert code == 0
    code, dimensions = run_json(db, capsys, "pattern", "dimensions", "PAT-1")
    assert code == 0
    assert dimensions["dimensions"][0]["name"] == "bore"
    code, _usage = _cmd(
        db,
        capsys,
        "pattern usage-record --code TU-1 --tooling PAT-1 --castings 120 --on 2026-12-11",
    )
    assert code == 0
    code, usage = run_json(db, capsys, "pattern", "usage", "PAT-1")
    assert code == 0
    assert usage["total_castings"] == 120
    code, amortisation = run_json(db, capsys, "pattern", "amortisation", "PAT-1")
    assert code == 0
    assert amortisation["tooling_code"] == "PAT-1"
    code, fleet = run_json(db, capsys, "pattern", "fleet-costs")
    assert code == 0
    assert fleet["replacement_candidates"] == []
    code, by_kind = run_json(db, capsys, "pattern", "repair-by-kind")
    assert code == 0
    assert by_kind["by_kind"][0]["kind"] == "pattern"
    assert by_kind["total_repair_cents"] == 0
    code, pattern_yield = run_json(db, capsys, "pattern", "yield")
    assert code == 0
    assert pattern_yield["patterns"][0]["tooling_code"] == "PAT-1"
    code, _moved = _cmd(
        db,
        capsys,
        "pattern move --code TM-1 --tooling PAT-1 --location Rack-B1 "
        "--reason reshuffle --moved-on 2026-12-12",
    )
    assert code == 0
    code, located = run_json(db, capsys, "pattern", "locate", "PAT-1")
    assert code == 0
    assert located["current_location"] == "Rack-B1"
    code, locations = run_json(db, capsys, "pattern", "location-report", "--as-of", "2026-12-20")
    assert code == 0
    assert locations["unlocated_active_tools"] == []


def test_pattern_inspection_and_repair_lists_cli(
    db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed_tooling(db, capsys)
    code, _inspection = _cmd(
        db,
        capsys,
        "pattern inspect --code TI-1 --tooling PAT-1 --kind visual "
        "--result pass --on 2026-12-20 --next-due-on 2027-03-20",
    )
    assert code == 0
    code, inspections = run_json(db, capsys, "pattern", "inspections", "--tooling", "PAT-1")
    assert code == 0
    assert inspections["inspections"][0]["code"] == "TI-1"
    code, _repair = _cmd(
        db,
        capsys,
        "pattern repair-open --code TR-1 --tooling PAT-1 "
        "--description gate-repair --started-on 2026-12-05 --cost 400.00",
    )
    assert code == 0
    code, cancelled = _cmd(db, capsys, "pattern repair-cancel TR-1 --reason deferred")
    assert code == 0
    assert cancelled["status"] == "cancelled"
    code, repairs = run_json(db, capsys, "pattern", "repairs", "--tooling", "PAT-1")
    assert code == 0
    assert repairs["repairs"][0]["code"] == "TR-1"


def test_pattern_unknown_command_is_typed_error(store: Store, tmp_path: Path) -> None:
    args = argparse.Namespace(pattern_command="bogus-command")
    config = Config(db_path=tmp_path / "cli.db", actor="sam")
    with pytest.raises(ValidationError, match="unknown pattern command") as raised:
        cli_pattern._pattern(store, config, args)
    assert raised.value.code == "validation"
