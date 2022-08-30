from pathlib import Path

import pytest

from cliutil import actor_json, run_json

Capsys = pytest.CaptureFixture[str]


def seed_customer_alloy(db: Path, capsys: Capsys) -> None:
    assert (
        actor_json(db, capsys, "sam", "customer", "add", "--code", "ACME", "--name", "Acme")[0] == 0
    )
    alloy = ("alloy", "add", "--code", "GJL250", "--name", "Grey", "--family", "iron")
    assert actor_json(db, capsys, "sam", *alloy)[0] == 0


def add_quote(db: Path, capsys: Capsys, *extra: str) -> tuple[int, dict]:
    argv = ("quote", "add", "--code", "Q-1", "--customer", "ACME")
    argv += ("--valid-until", "2027-01-31", "--lead-time-days", "45", *extra)
    return actor_json(db, capsys, "sam", *argv)


def add_line(db: Path, capsys: Capsys, quantity: str, weight: str, price: str) -> tuple[int, dict]:
    argv = ("quote", "line-add", "Q-1", "--part", "PH-100", "--alloy", "GJL250")
    argv += ("--quantity", quantity, "--casting-weight-kg", weight, "--unit-price", price)
    return actor_json(db, capsys, "sam", *argv)


def test_quote_flow_through_cli(db: Path, capsys: Capsys) -> None:
    seed_customer_alloy(db, capsys)
    card_argv = ("rate-card", "add", "--code", "RC-1", "--name", "Standard")
    card_argv += ("--material-per-kg", "0.80", "--energy-kwh-per-kg", "0.450")
    card_argv += ("--energy-price-per-kwh", "0.12", "--labour-minutes-per-unit", "35")
    card_argv += ("--labour-per-minute", "0.90", "--overhead-pct", "10")
    code, card = actor_json(db, capsys, "sam", *card_argv)
    assert code == 0
    assert card["material_cents_per_kg"] == 80
    assert card["energy_milli_kwh_per_kg"] == 450
    assert add_quote(db, capsys, "--rate-card", "RC-1")[0] == 0
    code, quote = add_line(db, capsys, "100", "12.5", "52.00")
    assert code == 0
    assert quote["total_cents"] == 520_000
    code, costing = run_json(db, capsys, "quote", "costing", "Q-1")
    assert code == 0
    assert costing["cost_cents"] == 463_925
    assert actor_json(db, capsys, "sam", "quote", "send", "Q-1")[0] == 0
    code, accepted = actor_json(
        db, capsys, "sam", "quote", "accept", "Q-1", "--as-of", "2027-01-10"
    )
    assert code == 0
    assert accepted["created_orders"] == ["Q-1-1"]
    code, listing = run_json(db, capsys, "quote", "list", "--status", "accepted")
    assert code == 0
    assert [row["code"] for row in listing["quotations"]] == ["Q-1"]


def test_quote_cli_refuses_fractional_cents(db: Path, capsys: Capsys) -> None:
    seed_customer_alloy(db, capsys)
    assert add_quote(db, capsys)[0] == 0
    code, _ = add_line(db, capsys, "1", "1", "1.234")
    assert code == 2
