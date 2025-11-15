"""Returnables: fleet arithmetic, deposit owed, over-send and
over-return refusal, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import returnables
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _fleet(store: Store) -> None:
    returnables.create_type(store, ACTOR, "STIL-1", "stillage", deposit_cents=25000, owned=100)


def test_units_out_and_deposit(foundry: Store) -> None:
    _fleet(foundry)
    row = returnables.record_movement(foundry, ACTOR, "M-1", "STIL-1", "out", 40)
    assert row["units_out"] == 40
    assert row["deposit_owed_cents"] == 1000000
    row = returnables.record_movement(foundry, ACTOR, "M-2", "STIL-1", "back", 30)
    assert row["units_out"] == 10
    assert row["return_rate_bp"] == 7500
    assert returnables.report(foundry)["low_return"][0]["code"] == "STIL-1"


def test_over_send_refused(foundry: Store) -> None:
    _fleet(foundry)
    with pytest.raises(ConflictError, match="on site"):
        returnables.record_movement(foundry, ACTOR, "M-1", "STIL-1", "out", 101)


def test_over_return_refused(foundry: Store) -> None:
    _fleet(foundry)
    returnables.record_movement(foundry, ACTOR, "M-1", "STIL-1", "out", 5)
    with pytest.raises(ConflictError, match="units of STIL-1 out"):
        returnables.record_movement(foundry, ACTOR, "M-2", "STIL-1", "back", 6)


def test_returnables_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _fleet(foundry)
    returnables.record_movement(foundry, ACTOR, "M-1", "STIL-1", "out", 40)
    returnables.record_movement(foundry, ACTOR, "M-2", "STIL-1", "back", 30)
    with restored(foundry, tmp_path) as fresh:
        assert returnables.get_type(fresh, "STIL-1")["deposit_owed_cents"] == 250000
