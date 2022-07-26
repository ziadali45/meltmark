from pathlib import Path

import pytest

from cliutil import actor_json, run_json
from meltmark.store import Store
from seed import seed_lot


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    path = tmp_path / "cli.db"
    store = Store(path)
    seed_lot(store)
    store.close()
    return path


def test_inspection_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sam = ("--actor", "sam")
    code, plan = run_json(
        db,
        capsys,
        *sam,
        "plan",
        "add",
        "--code",
        "IP-1",
        "--part",
        "PH-100",
        "--alloy",
        "GJL250",
        "--sample-size",
        "2",
    )
    assert (code, plan["sample_size"]) == (0, 2)
    code, plan = run_json(
        db,
        capsys,
        *sam,
        "plan",
        "check-add",
        "IP-1",
        "--name",
        "bore",
        "--kind",
        "dimensional",
        "--min",
        "49.90",
        "--max",
        "50.10",
        "--nominal",
        "50.00",
    )
    assert code == 0
    # Millimetres on the line, micrometres in storage.
    assert plan["checks"][0]["max_value"] == 50_100
    run_json(db, capsys, *sam, "plan", "check-add", "IP-1", "--name", "crack test", "--kind", "ndt")
    lee = ("--actor", "lee")
    code, inspection = run_json(
        db,
        capsys,
        *lee,
        "inspection",
        "open",
        "--code",
        "INSP-1",
        "--lot",
        "LOT-1",
        "--plan",
        "IP-1",
    )
    assert (code, inspection["heat_code"]) == (0, "H-1")
    code, inspection = actor_json(
        db,
        capsys,
        "lee",
        "inspection",
        "record",
        "INSP-1",
        "--check",
        "bore",
        "--measured-mm",
        "50.25",
    )
    assert inspection["failed_checks"] == ["bore"]
    actor_json(
        db,
        capsys,
        "lee",
        "inspection",
        "record",
        "INSP-1",
        "--check",
        "crack test",
        "--verdict",
        "pass",
    )
    code, inspection = run_json(
        db, capsys, *sam, "inspection", "decide", "INSP-1", "rejected", "--reason", "bore oversize"
    )
    assert (code, inspection["status"]) == (0, "rejected")
    code, ncr = run_json(
        db,
        capsys,
        *sam,
        "ncr",
        "raise",
        "--code",
        "NCR-1",
        "--lot",
        "LOT-1",
        "--reason",
        "dimensional",
        "--severity",
        "major",
        "--description",
        "Bore oversize",
        "--inspection",
        "INSP-1",
    )
    assert (code, ncr["status"], ncr["order_code"]) == (0, "open", "ORD-1")
    code, ncr = run_json(
        db, capsys, *sam, "ncr", "close", "NCR-1", "--disposition", "rework", "--note", "Re-bore"
    )
    assert (code, ncr["status"]) == (0, "closed")
    code, payload = run_json(db, capsys, "ncr", "list", "--lot", "LOT-1")
    assert [n["code"] for n in payload["nonconformances"]] == ["NCR-1"]
