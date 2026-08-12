"""Shared CLI test drivers: run main() and decode its JSON payload."""

import json
import shlex
from pathlib import Path

import pytest

from meltmark.cli import main


def run(db: Path, *argv: str) -> int:
    return main(["--db", str(db), *argv])


def run_json(db: Path, capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict]:
    code = run(db, "--json", *argv)
    out = capsys.readouterr().out
    return code, json.loads(out) if out.strip() else {}


def actor_command(
    db: Path, capsys: pytest.CaptureFixture[str], command: str, actor: str = "sam"
) -> tuple[int, dict]:
    """Run one shell-style command line as an actor, decoding JSON."""
    return run_json(db, capsys, "--actor", actor, *shlex.split(command))


def actor_json(
    db: Path, capsys: pytest.CaptureFixture[str], actor: str, *argv: str
) -> tuple[int, dict]:
    return run_json(db, capsys, "--actor", actor, *argv)


def seed_furnace(db: Path, capsys: pytest.CaptureFixture[str]) -> dict:
    """Add furnace F1 (1000 kg induction) through the CLI; returns payload."""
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
    return payload


def add_order(
    db: Path,
    capsys: pytest.CaptureFixture[str],
    code: str,
    quantity: str,
    casting_weight_kg: str,
    unit_price: str,
) -> tuple[int, dict]:
    """Add an ACME/GJL250/PH-100 order through the CLI."""
    return run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "order",
        "add",
        "--code",
        code,
        "--customer",
        "ACME",
        "--alloy",
        "GJL250",
        "--part",
        "PH-100",
        "--quantity",
        quantity,
        "--casting-weight-kg",
        casting_weight_kg,
        "--unit-price",
        unit_price,
    )


def add_customer(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Add customer CUST-1 (Acme) through the CLI."""
    code, _payload = actor_command(db, capsys, "customer add --code CUST-1 --name Acme")
    assert code == 0


def seed_alloy(db: Path) -> None:
    """Add the standard GJL250 alloy through the CLI, as several tests need."""
    code = run(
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
    assert code == 0
