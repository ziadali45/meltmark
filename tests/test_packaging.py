"""Packaging: spec limits, label serials, sealing and label checks."""

import pytest

from meltmark import packaging
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, seed_accepted_lot


def test_pack_limits(foundry: Store) -> None:
    packaging.create_pack_spec(
        foundry, ACTOR, "PK-1", "PH-100", "crate", 4,
        customer_code="ACME", tare_g=5000, max_gross_g=60_000,
    )  # fmt: skip
    with pytest.raises(ConflictError, match="exceeds pack spec 4 units"):
        packaging.pack_unit(foundry, ACTOR, "PU-1", "PK-1", 5, "LBL-001")
    with pytest.raises(ConflictError, match="exceeds pack spec maximum"):
        packaging.pack_unit(foundry, ACTOR, "PU-1", "PK-1", 4, "LBL-001", gross_g=61_000)
    unit = packaging.pack_unit(
        foundry, ACTOR, "PU-1", "PK-1", 4, "lbl-001", gross_g=55_000,
        packed_on="2026-12-25",
    )  # fmt: skip
    assert unit["label_serial"] == "LBL-001" and unit["status"] == "open"
    assert packaging.list_pack_specs(foundry, part_number="PH-100")[0]["code"] == "PK-1"
    packaging.set_pack_spec_status(foundry, ACTOR, "PK-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        packaging.pack_unit(foundry, ACTOR, "PU-2", "PK-1", 1, "LBL-002")


def test_pack_with_lot(store: Store) -> None:
    seed_accepted_lot(store)
    packaging.create_pack_spec(store, ACTOR, "PK-1", "PH-100", "box", 4)
    unit = packaging.pack_unit(store, ACTOR, "PU-1", "PK-1", 4, "LBL-1", lot_code="LOT-1")
    assert unit["lot_code"] == "LOT-1"
