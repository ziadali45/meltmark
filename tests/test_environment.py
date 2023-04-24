"""Waste and utilities: consignments, overlapping period refusal,
intensity against tonnes poured and target breaches."""

import pytest

from meltmark import environment
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def test_waste_and_utility_records(foundry: Store) -> None:
    waste = environment.record_waste(
        foundry, ACTOR, "WST-1", "slag", 2_500_000, "contractor",
        disposal_cost_cents=12_500, contractor="WasteCo", manifest_ref="MAN-1",
        recorded_on="2026-12-10",
    )  # fmt: skip
    assert waste["cost_cents_per_tonne"] == 5000
    environment.record_waste(
        foundry, ACTOR, "WST-2", "sand_waste", 1_000_000, "landfill", recorded_on="2026-12-12"
    )
    assert [w["code"] for w in environment.list_waste(foundry, stream="slag")] == ["WST-1"]
    assert len(environment.list_waste(foundry, since="2026-12-11")) == 1
    reading = environment.record_utility(
        foundry, ACTOR, "UTL-1", "water", 45_000_000, "litre",
        "2026-12-01", "2026-12-31", cost_cents=9000, meter="W-MAIN",
    )  # fmt: skip
    assert reading["quantity_milli"] == 45_000_000
    with pytest.raises(ConflictError, match="overlaps"):
        environment.record_utility(
            foundry, ACTOR, "UTL-2", "water", 1000, "litre",
            "2026-12-15", "2027-01-15", meter="W-MAIN",
        )  # fmt: skip
    # A different meter may cover the same period.
    environment.record_utility(
        foundry, ACTOR, "UTL-3", "water", 5000, "litre",
        "2026-12-01", "2026-12-31", meter="W-ANNEX",
    )  # fmt: skip
