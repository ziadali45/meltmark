"""Sand reclamation: recovery/LOI verdicts, energy cost per
tonne, retired guards and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import reclaim
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _reclaimer(store: Store) -> None:
    reclaim.register_reclaimer(store, ACTOR, "SR-1", "Thermal 1", "thermal", 2000)


def test_batch_within_limits(foundry: Store) -> None:
    _reclaimer(foundry)
    result = reclaim.record_batch(foundry, ACTOR, "RB-1", "SR-1", 10000, 9200, loi_bp=50)
    assert result["recorded_batch"]["verdict"] == "within"
    assert result["recorded_batch"]["recovery_bp"] == 9200


def test_low_recovery_action(foundry: Store) -> None:
    _reclaimer(foundry)
    result = reclaim.record_batch(foundry, ACTOR, "RB-1", "SR-1", 10000, 7000, loi_bp=50)
    assert result["recorded_batch"]["flags"] == ["recovery_rate"]


def test_high_loi_action(foundry: Store) -> None:
    _reclaimer(foundry)
    result = reclaim.record_batch(foundry, ACTOR, "RB-1", "SR-1", 10000, 9200, loi_bp=250)
    assert result["recorded_batch"]["flags"] == ["loss_on_ignition"]


def test_output_above_input_refused(foundry: Store) -> None:
    _reclaimer(foundry)
    with pytest.raises(ValidationError, match="exceeds input"):
        reclaim.record_batch(foundry, ACTOR, "RB-1", "SR-1", 1000, 1200)


def test_energy_cost_per_tonne(foundry: Store) -> None:
    _reclaimer(foundry)
    reclaim.record_batch(foundry, ACTOR, "RB-1", "SR-1", 10000, 10000, loi_bp=10)
    reclaim.record_energy(foundry, ACTOR, "RE-1", "SR-1", 500_000, cost_cents=9000)
    row = reclaim.reclaimer(foundry, "SR-1")
    assert row["energy_cents_per_tonne_milli"] == 900_000


def test_retired_reclaimer_closed(foundry: Store) -> None:
    _reclaimer(foundry)
    reclaim.set_reclaimer_status(foundry, ACTOR, "SR-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        reclaim.record_batch(foundry, ACTOR, "RB-1", "SR-1", 1000, 900)
    with pytest.raises(ConflictError, match="final"):
        reclaim.set_reclaimer_status(foundry, ACTOR, "SR-1", "running")


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _reclaimer(foundry)
    reclaim.record_batch(foundry, ACTOR, "RB-1", "SR-1", 10000, 9200, loi_bp=50)
    reclaim.record_energy(foundry, ACTOR, "RE-1", "SR-1", 400_000, cost_cents=7000)
    with restored(foundry, tmp_path) as fresh:
        row = reclaim.reclaimer(fresh, "SR-1")
        assert row["recovery_bp"] == 9200
        assert row["energy_cost_cents"] == 7000
        assert row["batches"][0]["verdict"] == "within"
