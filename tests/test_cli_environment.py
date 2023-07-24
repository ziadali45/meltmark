"""Environment CLI: waste, utility, target and report flow."""

from pathlib import Path

import pytest

from cliutil import actor_command, run_json


def test_environment_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, waste = actor_command(
        db,
        capsys,
        "environment waste-add --code WST-1 --stream slag --quantity-kg 2500 "
        "--disposal-method contractor --disposal-cost-cents 12500 "
        "--contractor WasteCo --recorded-on 2026-12-10",
    )
    assert code == 0 and waste["quantity_g"] == 2_500_000
    code, listing = run_json(db, capsys, "environment", "waste-list", "--stream", "slag")
    assert code == 0 and listing["waste"][0]["code"] == "WST-1"
    code, reading = actor_command(
        db,
        capsys,
        "environment utility-add --code UTL-1 --utility water --quantity 45000 "
        "--unit litre --period-start 2026-12-01 --period-end 2026-12-31 --meter W-MAIN",
    )
    assert code == 0 and reading["quantity_milli"] == 45_000_000
    code, utilities = run_json(db, capsys, "environment", "utility-list")
    assert code == 0 and utilities["utilities"][0]["code"] == "UTL-1"
    code, target = actor_command(
        db,
        capsys,
        "environment target-set --code TGT-1 --metric slag --limit 2000 --unit kg",
    )
    assert code == 0 and target["limit_milli"] == 2_000_000
    code, report = run_json(
        db, capsys, "environment", "report", "--since", "2026-12-01", "--until", "2026-12-31"
    )
    assert code == 1 and report["targets_breached"] == ["slag"]
