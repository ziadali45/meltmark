"""Warehouse CLI: bin, putaway, staging and report flow."""

from pathlib import Path

import pytest

from cliutil import actor_command, run_json


def test_warehouse_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, bin_row = actor_command(
        db, capsys, "warehouse bin-add --code A-01 --capacity 50 --zone A --aisle 01 --level 1"
    )
    assert code == 0 and bin_row["capacity_units"] == 50
    code, stock = actor_command(
        db,
        capsys,
        "warehouse putaway --code FG-1 --part PH-100 --quantity 20 --bin A-01 "
        "--revision B --unit-cost 25.00 --received-on 2026-11-01",
    )
    assert code == 0 and stock["value_cents"] == 50_000
    code, bins = run_json(db, capsys, "warehouse", "bin-list", "--zone", "A")
    assert code == 0 and bins["bins"][0]["used_units"] == 20
    actor_command(db, capsys, "warehouse bin-add --code A-02 --capacity 50 --zone A")
    code, moved = actor_command(db, capsys, "warehouse move FG-1 --to-bin A-02 --movement MOV-1")
    assert code == 0 and moved["bin_code"] == "A-02"
    code, picked = actor_command(
        db, capsys, "warehouse pick FG-1 --quantity 2 --movement MOV-2 --notes samples"
    )
    assert code == 0 and picked["quantity"] == 18
    code, held = actor_command(db, capsys, "warehouse quarantine FG-1 --movement MOV-3")
    assert code == 0 and held["status"] == "quarantined"
    code, released = actor_command(db, capsys, "warehouse release FG-1 --movement MOV-4")
    assert code == 0 and released["status"] == "available"
    actor_command(db, capsys, "customer add --code ACME --name Acme")
    actor_command(db, capsys, "shipment add --code SH-1 --customer ACME")
    code, staging = actor_command(
        db, capsys, "warehouse stage --code STG-1 --shipment SH-1 --stock FG-1 --quantity 10"
    )
    assert code == 0 and staging["status"] == "staged"
    code, listing = run_json(db, capsys, "warehouse", "staging-list", "--shipment", "SH-1")
    assert code == 0 and listing["staging"][0]["code"] == "STG-1"
    code, dispatched = actor_command(db, capsys, "warehouse staging-dispatch STG-1")
    assert code == 0 and dispatched["status"] == "dispatched"
    code, stock = run_json(db, capsys, "warehouse", "stock-show", "FG-1")
    assert code == 0 and stock["quantity"] == 8
    code, ageing = run_json(db, capsys, "warehouse", "ageing", "--as-of", "2026-12-25")
    assert code == 0 and ageing["buckets"]["31-60"]["units"] == 8
    code, report = run_json(db, capsys, "warehouse", "report", "--as-of", "2026-12-25")
    assert code == 0 and report["available_units"] == 8
    code, stocks = run_json(db, capsys, "warehouse", "stock-list", "--part", "PH-100")
    assert code == 0 and stocks["stock"][0]["code"] == "FG-1"
    code, blocked = actor_command(db, capsys, "warehouse bin-set-status A-01 blocked")
    assert code == 0 and blocked["status"] == "blocked"
    actor_command(
        db, capsys, "warehouse stage --code STG-2 --shipment SH-1 --stock FG-1 --quantity 3"
    )
    code, cancelled = actor_command(db, capsys, "warehouse staging-cancel STG-2")
    assert code == 0 and cancelled["status"] == "cancelled"
