from pathlib import Path

import pytest

from cliutil import run_json
from meltmark import shipments
from meltmark.store import Store
from seed import ACTOR, seed_accepted_lot
from test_cli_depth import act


def test_labour_cli_flow(melted_db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = act(
        melted_db,
        capsys,
        "employee",
        "add",
        "--code",
        "EMP-7",
        "--name",
        "Jo Fettler",
        "--role",
        "fettler",
        "--rate-per-minute",
        "0.50",
    )
    assert code == 0
    code, payload = act(
        melted_db,
        capsys,
        "labour",
        "book",
        "--code",
        "LB-1",
        "--employee",
        "EMP-7",
        "--target-kind",
        "order",
        "--target",
        "ORD-1",
        "--minutes",
        "600",
        "--date",
        "2026-12-26",
    )
    assert (payload["regular_minutes"], payload["overtime_minutes"]) == (480, 120)
    code, payload = run_json(melted_db, capsys, "labour", "list", "--employee", "EMP-7")
    assert len(payload["bookings"]) == 1
    code, payload = run_json(melted_db, capsys, "labour", "order-cost", "ORD-1")
    assert payload["minutes"] == 600
    code, payload = run_json(melted_db, capsys, "labour", "report")
    assert payload["by_employee"][0]["employee_code"] == "EMP-7"


def test_safety_cli_flow(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = act(
        db,
        capsys,
        "safety",
        "incident-add",
        "--code",
        "INC-1",
        "--kind",
        "near_miss",
        "--severity",
        "medium",
        "--description",
        "Spill contained",
    )
    assert payload["status"] == "open"
    code, _ = act(db, capsys, "safety", "incident-update", "INC-1", "investigating")
    assert code == 0
    code, payload = act(
        db,
        capsys,
        "safety",
        "incident-update",
        "INC-1",
        "closed",
        "--corrective-action",
        "Bund installed",
    )
    assert payload["status"] == "closed"
    code, payload = run_json(db, capsys, "safety", "incident-list")
    assert len(payload["incidents"]) == 1
    code, _ = act(
        db,
        capsys,
        "safety",
        "permit-add",
        "--code",
        "PER-1",
        "--name",
        "Stack",
        "--kind",
        "environmental",
        "--valid-from",
        "2026-01-01",
        "--expires-on",
        "2026-12-31",
    )
    assert code == 0
    code, payload = run_json(db, capsys, "safety", "permit-list", "--as-of", "2026-12-15")
    assert payload["permits"][0]["state"] == "expiring_soon"
    code, payload = act(
        db,
        capsys,
        "safety",
        "emissions-add",
        "--code",
        "EM-1",
        "--pollutant",
        "particulates",
        "--measured",
        "60",
        "--limit",
        "50",
        "--permit",
        "PER-1",
    )
    assert (code, payload["verdict"]) == (1, "over_limit")
    code, _ = act(db, capsys, "safety", "permit-set-status", "PER-1", "suspended")
    assert code == 0
    code, _ = act(
        db,
        capsys,
        "safety",
        "inspection-schedule",
        "--code",
        "EI-1",
        "--equipment-kind",
        "ppe",
        "--equipment",
        "RESP-1",
        "--due-on",
        "2026-12-01",
    )
    assert code == 0
    code, _ = run_json(db, capsys, "safety", "inspection-list", "--as-of", "2026-12-15")
    assert code == 1  # overdue present
    code, payload = act(
        db, capsys, "safety", "inspection-complete", "EI-1", "pass", "--inspected-on", "2026-12-16"
    )
    assert payload["result"] == "pass"
    code, payload = run_json(db, capsys, "safety", "report", "--as-of", "2026-12-15")
    assert payload["emissions_over_limit"] == 1


def test_return_cli_flow(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "cli.db"
    store = Store(path)
    seed_accepted_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 4)
    shipments.dispatch_shipment(store, ACTOR, "SH-1", at="2026-12-27T08:00:00+00:00")
    store.close()
    code, payload = act(
        path,
        capsys,
        "return",
        "authorise",
        "--code",
        "RMA-1",
        "--shipment",
        "SH-1",
        "--reason",
        "crack",
        "LOT-1=1",
    )
    assert payload["status"] == "authorised"
    code, payload = run_json(path, capsys, "return", "show", "RMA-1")
    assert payload["code"] == "RMA-1"
    code, payload = run_json(path, capsys, "return", "list", "--customer", "ACME")
    assert len(payload["returns"]) == 1
    code, _ = act(path, capsys, "return", "receive", "RMA-1", "LOT-1=1")
    assert code == 0
    code, payload = act(
        path,
        capsys,
        "return",
        "disposition",
        "RMA-1",
        "--lot",
        "LOT-1",
        "--disposition",
        "credit",
        "--credit-note",
        "CN-1",
    )
    assert payload["lines"][0]["credit_note_code"] == "CN-1"
    code, payload = act(path, capsys, "return", "close", "RMA-1")
    assert payload["status"] == "closed"
    code, payload = run_json(path, capsys, "return", "report")
    assert payload["by_customer"][0]["return_rate_bp"] == 2_500
    code, _ = act(
        path,
        capsys,
        "return",
        "authorise",
        "--code",
        "RMA-2",
        "--shipment",
        "SH-1",
        "--reason",
        "porosity",
        "LOT-1=1",
    )
    assert code == 0
    code, payload = act(path, capsys, "return", "reject", "RMA-2", "--reason", "not ours")
    assert payload["status"] == "rejected"
