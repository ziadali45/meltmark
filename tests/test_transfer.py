import os
import stat
from pathlib import Path

import pytest

from meltmark import (
    alloys,
    backup,
    customers,
    exporting,
    furnaces,
    heats,
    orders,
    tooling,
    transfer,
)
from meltmark.errors import ValidationError
from meltmark.store import Store


def seed(store: Store) -> None:
    alloys.create_alloy(store, "sam", "GJL250", "Grey iron", "iron", 1200, 1400)
    alloys.set_chemistry(store, "sam", "GJL250", "C", 320, 360, 340)
    customers.create_customer(store, "sam", "ACME", "Acme", "ops@acme.example")
    tooling.create_tooling(store, "sam", "PAT-1", "pattern", "Housing", alloy_code="GJL250")
    furnaces.create_furnace(store, "sam", "F1", "Induction", "induction", 1_000_000, 50)
    orders.create_order(
        store,
        "sam",
        "ORD-1",
        "ACME",
        "GJL250",
        "PH-100",
        40,
        12_500,
        4599,
        tooling_code="PAT-1",
    )
    heats.create_heat(store, "sam", "H-1", "F1", "GJL250")
    heats.add_charge(store, "sam", "H-1", "pig_iron", "Pig", 800_000, 55)


def test_export_bundle_uses_codes(store: Store) -> None:
    seed(store)
    bundle = exporting.export_bundle(store)
    assert bundle["version"] == 1
    assert bundle["alloys"][0]["chemistry"] == [
        {"element": "C", "min_bp": 320, "max_bp": 360, "target_bp": 340}
    ]
    assert bundle["orders"][0]["customer_code"] == "ACME"
    assert bundle["orders"][0]["tooling_code"] == "PAT-1"
    assert bundle["heats"][0]["charge"][0]["mass_g"] == 800_000
    assert "id" not in bundle["alloys"][0]


def test_import_reference_data_with_partial_errors(store: Store, tmp_path: Path) -> None:
    seed(store)
    bundle = exporting.export_bundle(store)
    bundle = {k: bundle[k] for k in ("version", "alloys", "customers", "tooling", "furnaces")}
    bundle["alloys"].append({"code": "BAD", "name": "x", "family": "unobtainium"})
    bundle["customers"].append({"code": "ACME", "name": "duplicate"})
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, "sam", bundle)
        assert result["partial"] is True
        assert result["imported"] == {
            "alloys": 1,
            "customers": 1,
            "tooling": 1,
            "furnaces": 1,
            "orders": 0,
            "heats": 0,
        }
        assert [(e["section"], e["index"]) for e in result["errors"]] == [
            ("alloys", 1),
            ("customers", 1),
        ]
        assert alloys.get_alloy(fresh, "GJL250")["chemistry"][0]["element"] == "C"
        assert tooling.get_tooling(fresh, "PAT-1")["alloy_code"] == "GJL250"
    finally:
        fresh.close()


def test_import_rejects_bad_bundle_shape(store: Store) -> None:
    with pytest.raises(ValidationError, match="version"):
        transfer.import_bundle(store, "sam", {"version": 99})
    with pytest.raises(ValidationError, match="unknown sections"):
        transfer.import_bundle(store, "sam", {"version": 1, "widgets": []})
    result = transfer.import_bundle(
        store, "sam", {"version": 1, "alloys": [{"code": "X", "surprise": 1}]}
    )
    assert result["partial"] is True
    assert "unknown fields" in result["errors"][0]["error"]


def test_full_round_trip(store: Store, tmp_path: Path) -> None:
    seed(store)
    orders.transition(store, "sam", "ORD-1", "confirmed")
    heats.transition(store, "sam", "H-1", "melted")
    heats.record_outcome(store, "sam", "H-1", 780_000, 624_000, 120_000)
    bundle = exporting.export_bundle(store)
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, "sam", bundle)
        assert result["errors"] == []
        assert result["imported"]["orders"] == 1
        assert result["imported"]["heats"] == 1
        assert exporting.export_bundle(fresh) == bundle
        # Lining wear recorded once, not once per import step.
        assert furnaces.get_furnace(fresh, "F1")["lining_heats"] == 1
    finally:
        fresh.close()


def test_backup_and_restore(store: Store, tmp_path: Path) -> None:
    seed(store)
    backup_path = tmp_path / "backup.db"
    result = backup.backup(store, backup_path)
    assert result["bytes"] > 0
    assert stat.S_IMODE(os.stat(backup_path).st_mode) == 0o600
    with pytest.raises(ValidationError, match="already exists"):
        backup.backup(store, backup_path)
    restored = tmp_path / "restored.db"
    out = backup.restore(backup_path, restored)
    assert out["alloys"] == 1
    check = Store(restored)
    try:
        assert alloys.get_alloy(check, "GJL250")["name"] == "Grey iron"
    finally:
        check.close()
    with pytest.raises(ValidationError, match="does not exist"):
        backup.restore(tmp_path / "nope.db", tmp_path / "x.db")
