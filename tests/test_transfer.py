import os
import stat
from pathlib import Path

import pytest

from meltmark import (
    alloys,
    backup,
    exporting,
    furnaces,
    heats,
    tooling,
    transfer,
)
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import seed_foundry


def seed(store: Store) -> None:
    seed_foundry(store)


def test_export_bundle_uses_codes(store: Store) -> None:
    seed(store)
    bundle = exporting.export_bundle(store)
    assert bundle["version"] == 2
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
            "tooling": 2,  # pattern and core box from the shared seed
            "furnaces": 1,
            "orders": 0,
            "heats": 0,
            "ladles": 0,
            "molds": 0,
            "cores": 0,
            "pours": 0,
            "lots": 0,
            "treatment_units": 0,
            "treatment_cycles": 0,
            "inspection_plans": 0,
            "inspections": 0,
            "nonconformances": 0,
            "material_lots": 0,
            "material_consumptions": 0,
            "material_adjustments": 0,
            "meter_readings": 0,
            "energy_entries": 0,
            "maintenance_plans": 0,
            "work_orders": 0,
            "relining_records": 0,
            "audit": 0,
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
    # A version 1 bundle still imports; sections it lacks import as empty.
    legacy = transfer.import_bundle(store, "sam", {"version": 1, "customers": []})
    assert legacy["errors"] == []
    result = transfer.import_bundle(
        store, "sam", {"version": 1, "alloys": [{"code": "X", "surprise": 1}]}
    )
    assert result["partial"] is True
    assert "unknown fields" in result["errors"][0]["error"]


def test_full_round_trip(store: Store, tmp_path: Path) -> None:
    seed(store)  # order arrives confirmed from the shared seed
    heats.transition(store, "sam", "H-1", "melted")
    heats.record_outcome(store, "sam", "H-1", 780_000, 624_000, 120_000)
    bundle = exporting.export_bundle(store)
    fresh = Store(tmp_path / "fresh.db")
    try:
        result = transfer.import_bundle(fresh, "sam", bundle)
        assert result["errors"] == []
        assert result["imported"]["orders"] == 1
        assert result["imported"]["heats"] == 1
        exported = exporting.export_bundle(fresh)
        # Every section round-trips exactly; audit is append-only, so the
        # imported trail is present plus the import's own audit entries.
        assert {k: v for k, v in exported.items() if k != "audit"} == {
            k: v for k, v in bundle.items() if k != "audit"
        }
        for entry in bundle["audit"]:
            assert entry in exported["audit"]
        assert len(exported["audit"]) > len(bundle["audit"])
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
        assert alloys.get_alloy(check, "GJL250")["name"] == "Grey iron 250"
    finally:
        check.close()
    with pytest.raises(ValidationError, match="does not exist"):
        backup.restore(tmp_path / "nope.db", tmp_path / "x.db")
