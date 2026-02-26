"""Thermocouple tips: single-reading consumption, verdict
mix and suspect batches."""

from pathlib import Path

import pytest

from meltmark import tips
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def test_reading_consumes_tip(foundry: Store) -> None:
    tips.create_tip(foundry, ACTOR, "TIP-1", "type_k", batch="B-1")
    tip = tips.record_reading(foundry, ACTOR, "RDG-1", "TIP-1", "HEAT-1", 1450, "good")
    assert tip["status"] == "used"
    assert tip["reading"]["reading_c"] == 1450
    with pytest.raises(ValidationError, match="not in stock"):
        tips.record_reading(foundry, ACTOR, "RDG-2", "TIP-1", "HEAT-1", 1450, "good")


def test_suspect_batch(foundry: Store) -> None:
    for index, verdict in enumerate(("good", "open_circuit", "wild")):
        tips.create_tip(foundry, ACTOR, f"TIP-{index}", "type_s", batch="B-9")
        tips.record_reading(foundry, ACTOR, f"RDG-{index}", f"TIP-{index}", "HEAT-1", 1400, verdict)
    report = tips.report(foundry)
    assert report["used"] == 3
    assert report["suspect_batches"] == ["B-9"]


def test_tip_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    tips.create_tip(foundry, ACTOR, "TIP-1", "type_r", batch="B-1")
    tips.record_reading(foundry, ACTOR, "RDG-1", "TIP-1", "HEAT-1", 1500, "slow")
    with restored(foundry, tmp_path) as fresh:
        tip = tips.get_tip(fresh, "TIP-1")
        assert tip["reading"]["verdict"] == "slow"
