"""Die casting: runs advance the die shot counter, service
resets it, maintenance refusal, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import die_casting
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _cell(store: Store) -> None:
    die_casting.create_cell(store, ACTOR, "DC-1", "Cell 1", clamp_tonnes=800)
    die_casting.create_die(
        store, ACTOR, "DIE-1", part_number="P-100", cavities=4, service_interval_shots=1000
    )


def test_run_yield_and_service_due(foundry: Store) -> None:
    _cell(foundry)
    cell = die_casting.record_run(
        foundry, ACTOR, "RUN-1", "DC-1", "DIE-1", 1200, 4560, scrap_castings=240
    )
    assert cell["yield_bp"] == 9500
    assert die_casting.get_die(foundry, "DIE-1")["service_due"] is True
    assert die_casting.report(foundry)["service_due"][0]["code"] == "DIE-1"
    die = die_casting.service_die(foundry, ACTOR, "DIE-1")
    assert die["shots_since_service"] == 0
    assert die["service_due"] is False


def test_die_in_service_cannot_run(foundry: Store) -> None:
    _cell(foundry)
    die_casting.set_die_status(foundry, ACTOR, "DIE-1", "service")
    with pytest.raises(ConflictError, match="is service"):
        die_casting.record_run(foundry, ACTOR, "RUN-1", "DC-1", "DIE-1", 10, 40)


def test_cell_in_maintenance_cannot_run(foundry: Store) -> None:
    _cell(foundry)
    die_casting.set_cell_status(foundry, ACTOR, "DC-1", "maintenance")
    with pytest.raises(ConflictError, match="is maintenance"):
        die_casting.record_run(foundry, ACTOR, "RUN-1", "DC-1", "DIE-1", 10, 40)


def test_low_yield_reported(foundry: Store) -> None:
    _cell(foundry)
    die_casting.record_run(foundry, ACTOR, "RUN-1", "DC-1", "DIE-1", 100, 300, scrap_castings=100)
    assert die_casting.report(foundry)["low_yield"][0]["yield_bp"] == 7500


def test_die_casting_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _cell(foundry)
    die_casting.record_run(foundry, ACTOR, "RUN-1", "DC-1", "DIE-1", 1200, 4560, scrap_castings=240)
    with restored(foundry, tmp_path) as fresh:
        assert die_casting.get_die(fresh, "DIE-1")["service_due"] is True
        assert die_casting.get_cell(fresh, "DC-1")["yield_bp"] == 9500
