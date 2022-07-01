import json
from pathlib import Path

import pytest

from meltmark.cli import main
from meltmark.migrations import MIGRATIONS


def run(db: Path, *argv: str) -> int:
    return main(["--db", str(db), *argv])


def run_json(db: Path, capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict]:
    code = run(db, "--json", *argv)
    out = capsys.readouterr().out
    return code, json.loads(out) if out.strip() else {}


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    return tmp_path / "cli.db"


def test_init_and_alloy_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = run_json(db, capsys, "init")
    assert code == 0
    assert payload["schema_version"] == MIGRATIONS[-1][0]
    # Mutations require an actor.
    assert run(db, "alloy", "add", "--code", "GJL250", "--name", "Grey", "--family", "iron") == 2
    capsys.readouterr()
    code, payload = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "alloy",
        "add",
        "--code",
        "GJL250",
        "--name",
        "Grey iron",
        "--family",
        "iron",
    )
    assert code == 0
    assert payload["code"] == "GJL250"
    assert (
        run(
            db,
            "--actor",
            "sam",
            "alloy",
            "chemistry-set",
            "GJL250",
            "--element",
            "C",
            "--min",
            "3.20",
            "--max",
            "3.60",
        )
        == 0
    )
    capsys.readouterr()
    code, payload = run_json(db, capsys, "alloy", "chemistry-check", "GJL250", "C=3.40")
    assert (code, payload["passed"]) == (0, True)
    code, payload = run_json(db, capsys, "alloy", "chemistry-check", "GJL250", "C=3.00")
    assert (code, payload["passed"]) == (1, False)
    assert run(db, "alloy", "show", "NOPE") == 1
    capsys.readouterr()


def test_text_output_and_customer(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(db, "--actor", "sam", "customer", "add", "--code", "ACME", "--name", "Acme") == 0
    out = capsys.readouterr().out
    assert "code: ACME" in out
    assert run(db, "customer", "list") == 0
    assert "ACME" in capsys.readouterr().out


def test_tooling_and_furnace_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        run(
            db,
            "--actor",
            "sam",
            "tooling",
            "add",
            "--code",
            "PAT-1",
            "--kind",
            "pattern",
            "--name",
            "Housing",
            "--cavities",
            "2",
        )
        == 0
    )
    capsys.readouterr()
    code, payload = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "furnace",
        "add",
        "--code",
        "F1",
        "--name",
        "Induction 1",
        "--kind",
        "induction",
        "--capacity-kg",
        "1000",
        "--lining-limit",
        "50",
    )
    assert code == 0
    assert payload["capacity_g"] == 1_000_000
    assert payload["lining_remaining"] == 50
    assert run(db, "--actor", "sam", "tooling", "set-status", "PAT-1", "maintenance") == 0
    capsys.readouterr()
    code, payload = run_json(db, capsys, "tooling", "list", "--status", "maintenance")
    assert [t["code"] for t in payload["tooling"]] == ["PAT-1"]


def test_order_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(
        db,
        "--actor",
        "sam",
        "alloy",
        "add",
        "--code",
        "GJL250",
        "--name",
        "Grey",
        "--family",
        "iron",
    )
    run(db, "--actor", "sam", "customer", "add", "--code", "ACME", "--name", "Acme")
    capsys.readouterr()
    code, payload = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "order",
        "add",
        "--code",
        "ORD-1",
        "--customer",
        "ACME",
        "--alloy",
        "GJL250",
        "--part",
        "PH-100",
        "--quantity",
        "40",
        "--casting-weight-kg",
        "12.5",
        "--unit-price",
        "45.99",
    )
    assert code == 0
    assert payload["total_cents"] == 40 * 4599
    # Fractional cents are refused, exit 2.
    assert (
        run(
            db,
            "--actor",
            "sam",
            "order",
            "add",
            "--code",
            "ORD-2",
            "--customer",
            "ACME",
            "--alloy",
            "GJL250",
            "--part",
            "PH-100",
            "--quantity",
            "1",
            "--casting-weight-kg",
            "1",
            "--unit-price",
            "1.234",
        )
        == 2
    )
    capsys.readouterr()
    assert run(db, "--actor", "sam", "order", "transition", "ORD-1", "completed") == 1
    capsys.readouterr()
    code, payload = run_json(
        db, capsys, "--actor", "sam", "order", "transition", "ORD-1", "confirmed"
    )
    assert (code, payload["status"]) == (0, "confirmed")


def test_heat_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(
        db,
        "--actor",
        "sam",
        "alloy",
        "add",
        "--code",
        "GJL250",
        "--name",
        "Grey",
        "--family",
        "iron",
    )
    run(
        db,
        "--actor",
        "sam",
        "furnace",
        "add",
        "--code",
        "F1",
        "--name",
        "F",
        "--kind",
        "induction",
        "--capacity-kg",
        "1000",
        "--lining-limit",
        "50",
    )
    run(
        db, "--actor", "sam", "heat", "add", "--code", "H-1", "--furnace", "F1", "--alloy", "GJL250"
    )
    run(
        db,
        "--actor",
        "sam",
        "heat",
        "charge-add",
        "H-1",
        "--kind",
        "pig_iron",
        "--description",
        "Pig",
        "--mass-kg",
        "800",
        "--cost-per-kg",
        "0.55",
    )
    capsys.readouterr()
    assert run(db, "--actor", "sam", "heat", "transition", "H-1", "melted") == 0
    capsys.readouterr()
    code, payload = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "heat",
        "outcome",
        "H-1",
        "--poured-kg",
        "780",
        "--good-kg",
        "624",
        "--returns-kg",
        "120",
    )
    assert code == 0
    assert payload["yield_bp"] == 7800
    code, payload = run_json(
        db,
        capsys,
        "heat",
        "plan-charge",
        "--total-kg",
        "1000",
        "pig_iron=50",
        "returns=30",
        "scrap=20",
    )
    assert code == 0
    assert {p["kind"]: p["mass_g"] for p in payload["plan"]} == {
        "pig_iron": 500_000,
        "returns": 300_000,
        "scrap": 200_000,
    }


def test_report_and_audit_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(
        db,
        "--actor",
        "sam",
        "alloy",
        "add",
        "--code",
        "GJL250",
        "--name",
        "Grey",
        "--family",
        "iron",
    )
    capsys.readouterr()
    code, payload = run_json(db, capsys, "report", "summary")
    assert code == 0
    assert payload["counts"]["alloys"] == 1
    assert payload["open_order_value_cents"] == 0
    code, payload = run_json(db, capsys, "audit", "list", "--entity", "alloy")
    assert code == 0
    assert payload["audit"][0]["actor"] == "sam"
    assert payload["audit"][0]["action"] == "create"


def test_export_import_backup_restore_cli(
    db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(
        db,
        "--actor",
        "sam",
        "alloy",
        "add",
        "--code",
        "GJL250",
        "--name",
        "Grey",
        "--family",
        "iron",
    )
    capsys.readouterr()
    bundle_path = tmp_path / "bundle.json"
    assert run(db, "export", "--out", str(bundle_path)) == 0
    capsys.readouterr()
    fresh = tmp_path / "fresh.db"
    code, payload = run_json(fresh, capsys, "--actor", "sam", "import", str(bundle_path))
    assert code == 0
    assert payload["imported"]["alloys"] == 1
    # Importing again is partial: the alloy already exists.
    code, payload = run_json(fresh, capsys, "--actor", "sam", "import", str(bundle_path))
    assert code == 1
    assert payload["partial"] is True
    backup_path = tmp_path / "backup.db"
    assert run(db, "backup", str(backup_path)) == 0
    capsys.readouterr()
    restored = tmp_path / "restored.db"
    assert run(restored, "restore", str(backup_path)) == 0
    capsys.readouterr()
    code, payload = run_json(restored, capsys, "alloy", "list")
    assert [a["code"] for a in payload["alloys"]] == ["GJL250"]


def test_bad_input_exit_2(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        run(db, "alloy", "add", "--code", "X", "--name", "x", "--family", "unobtainium")
    assert exc.value.code == 2
    capsys.readouterr()


def test_duplicate_assignment_refused(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # A repeated recipe kind must not silently overwrite the first share.
    code = run(db, "heat", "plan-charge", "--total-kg", "100", "ingot=50", "ingot=50")
    assert code == 2
    assert "given twice" in capsys.readouterr().err
    code = run(db, "heat", "plan-charge", "--total-kg", "100", "ingot")
    assert code == 2
    capsys.readouterr()
