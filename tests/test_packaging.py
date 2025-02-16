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


def test_label_check_gates_sealing(foundry: Store) -> None:
    packaging.create_pack_spec(foundry, ACTOR, "PK-1", "PH-100", "crate", 4)
    packaging.pack_unit(foundry, ACTOR, "PU-1", "PK-1", 4, "LBL-001")
    with pytest.raises(ConflictError, match="no matching label check"):
        packaging.seal_unit(foundry, ACTOR, "PU-1")
    bad = packaging.check_label(foundry, ACTOR, "LC-1", "PU-1", scanned_serial="LBL-999")
    assert bad["result"] == "mismatch"
    with pytest.raises(ConflictError, match="no matching label check"):
        packaging.seal_unit(foundry, ACTOR, "PU-1")
    good = packaging.check_label(
        foundry, ACTOR, "LC-2", "PU-1", scanned_serial="lbl-001", checked_by="lee"
    )
    assert good["result"] == "match"
    sealed = packaging.seal_unit(foundry, ACTOR, "PU-1")
    assert sealed["status"] == "sealed"
    dispatched = packaging.dispatch_unit(foundry, ACTOR, "PU-1", "SH-1")
    assert dispatched["status"] == "dispatched"
    report = packaging.packaging_report(foundry)
    assert report["by_status"] == {"dispatched": 1}
    assert report["label_checks"] == {"match": 1, "mismatch": 1}
    assert packaging.list_packed_units(foundry, status="dispatched")[0]["code"] == "PU-1"


def test_list_packed_units_batches_label_checks(foundry: Store) -> None:
    packaging.create_pack_spec(foundry, ACTOR, "PK-1", "PH-100", "crate", 4)
    packaging.pack_unit(foundry, ACTOR, "PU-1", "PK-1", 4, "LBL-001", packed_on="2026-12-25")
    packaging.pack_unit(foundry, ACTOR, "PU-2", "PK-1", 2, "LBL-002", packed_on="2026-12-25")
    packaging.check_label(foundry, ACTOR, "LC-1", "PU-1", scanned_serial="LBL-999")
    packaging.check_label(foundry, ACTOR, "LC-2", "PU-1", scanned_serial="LBL-001")
    units = {unit["code"]: unit for unit in packaging.list_packed_units(foundry)}
    assert [check["code"] for check in units["PU-1"]["label_checks"]] == ["LC-1", "LC-2"]
    assert units["PU-1"]["spec_code"] == "PK-1"
    assert units["PU-2"]["label_checks"] == []
    assert units["PU-2"]["quantity"] == 2
