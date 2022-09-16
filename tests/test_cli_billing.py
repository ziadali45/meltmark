from pathlib import Path

import pytest

from cliutil import actor_json, run_json
from meltmark import shipments
from meltmark.store import Store
from seed import ACTOR, seed_accepted_lot

Capsys = pytest.CaptureFixture[str]


def test_billing_flow_through_cli(tmp_path: Path, capsys: Capsys) -> None:
    db = tmp_path / "cli.db"
    store = Store(db)
    seed_accepted_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 3)
    shipments.dispatch_shipment(store, ACTOR, "SH-1", at="2026-12-27T08:00:00+00:00")
    store.close()
    add = ("invoice", "add", "--code", "INV-1", "--shipment", "SH-1", "--tax-pct", "20")
    code, invoice = actor_json(db, capsys, "sam", *add)
    assert code == 0
    assert invoice["total_cents"] == 16_556
    issue = ("invoice", "issue", "INV-1", "--issued-at", "2027-01-05", "--terms-days", "30")
    assert actor_json(db, capsys, "sam", *issue)[0] == 0
    pay = ("payment", "add", "--code", "PAY-1", "--customer", "ACME", "--amount", "100.00")
    pay += ("--received-at", "2027-01-20")
    assert actor_json(db, capsys, "sam", *pay)[0] == 0
    code, payment = actor_json(db, capsys, "sam", "payment", "allocate", "PAY-1")
    assert code == 0
    assert payment["allocated_cents"] == 10_000
    code, ageing = run_json(db, capsys, "invoice", "ageing", "--as-of", "2027-02-15")
    assert code == 0
    assert ageing["totals"]["days_1_30"] == 6_556
    code, statement = run_json(db, capsys, "invoice", "statement", "--customer", "ACME")
    assert code == 0
    assert statement["balance_cents"] == 6_556
    credit = ("credit", "add", "--code", "CN-1", "--customer", "ACME", "--amount", "10.00")
    credit += ("--reason", "returned casting", "--invoice", "INV-1", "--return-ref", "RMA-1")
    assert actor_json(db, capsys, "sam", *credit)[0] == 0
    assert actor_json(db, capsys, "sam", "credit", "apply", "CN-1")[0] == 0
    code, shown = run_json(db, capsys, "invoice", "show", "INV-1")
    assert code == 0
    assert shown["balance_cents"] == 5_556
