from pathlib import Path

import pytest

from cliutil import actor_json, run_json

Capsys = pytest.CaptureFixture[str]


def test_purchase_flow_through_cli(db: Path, capsys: Capsys) -> None:
    supplier = ("supplier", "add", "--code", "FERRO-CO", "--name", "Ferro Alloys Ltd")
    supplier += ("--lead-time-days", "14", "--payment-terms-days", "30")
    assert actor_json(db, capsys, "sam", *supplier)[0] == 0
    order = ("purchase", "add", "--code", "PO-1", "--supplier", "FERRO-CO")
    assert actor_json(db, capsys, "sam", *order)[0] == 0
    line = ("purchase", "line-add", "PO-1", "--kind", "ferroalloy", "--mass-kg", "50")
    line += ("--cost-per-kg", "3.20", "--grade", "FeSi75")
    assert actor_json(db, capsys, "sam", *line)[0] == 0
    send = ("purchase", "send", "PO-1", "--at", "2027-01-02T08:00:00+00:00")
    assert actor_json(db, capsys, "sam", *send)[0] == 0
    receive = ("purchase", "receive", "PO-1", "--line", "1", "--receipt-code", "GR-1")
    receive += ("--lot-code", "FESI-1", "--mass-kg", "20")
    code, _ = actor_json(db, capsys, "sam", *receive)
    assert code == 2  # ferroalloy without a certificate
    receive += ("--cert-ref", "CERT-1", "--chemistry", "Si=75")
    code, receipt = actor_json(db, capsys, "sam", *receive)
    assert code == 0
    assert receipt["purchase_order_status"] == "partially_received"
    code, performance = run_json(db, capsys, "supplier", "performance")
    assert code == 0
    assert performance["suppliers"][0]["received_value_cents"] == 6_400
    code, receipts = run_json(db, capsys, "purchase", "receipts", "--purchase-order", "PO-1")
    assert code == 0
    assert [row["code"] for row in receipts["receipts"]] == ["GR-1"]
