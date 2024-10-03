"""Bundle version 8: new sections round-trip, version 7 bundles
without them still import, audit stays append-only."""

from pathlib import Path

from meltmark import agreements, exporting, line_balance, transfer
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def test_v8_sections_round_trip(foundry: Store, tmp_path: Path) -> None:
    agreements.create_agreement(foundry, ACTOR, "QA-1", "ACME", "Quality agreement", "2027-01-01")
    line_balance.create_line(foundry, ACTOR, "LINE-1", "Main line", 450, 30)
    bundle = exporting.export_bundle(foundry)
    assert bundle["version"] == 9
    assert [row["code"] for row in bundle["quality_agreements"]] == ["QA-1"]
    assert [row["code"] for row in bundle["moulding_lines"]] == ["LINE-1"]
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        assert agreements.get_agreement(fresh, "QA-1")["customer_code"] == "ACME"
        assert line_balance.get_line(fresh, "LINE-1")["name"] == "Main line"
    finally:
        fresh.close()


def test_v7_bundle_without_new_sections_imports(foundry: Store, tmp_path: Path) -> None:
    bundle = exporting.export_bundle(foundry)
    bundle["version"] = 7
    for section in (
        "quality_agreements",
        "uncertainty_budgets",
        "moulding_lines",
        "supplier_ppap_links",
    ):
        bundle.pop(section, None)
    fresh = Store(tmp_path / "v7.db")
    try:
        result = transfer.import_bundle(fresh, ACTOR, bundle)
        assert result["errors"] == [], result["errors"]
        assert agreements.list_agreements(fresh) == []
    finally:
        fresh.close()


def test_import_appends_audit(foundry: Store, tmp_path: Path) -> None:
    bundle = exporting.export_bundle(foundry)
    fresh = Store(tmp_path / "audit.db")
    try:
        transfer.import_bundle(fresh, ACTOR, bundle)
        first = fresh.one("SELECT COUNT(*) AS n FROM audit")
        assert first is not None and first["n"] > 0
        transfer.import_bundle(fresh, ACTOR, bundle)
        second = fresh.one("SELECT COUNT(*) AS n FROM audit")
        assert second is not None and second["n"] >= first["n"]
    finally:
        fresh.close()
