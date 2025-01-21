"""Lockout/tagout: activation refuses incomplete energy sources,
and a passed audit is the annual review."""

from pathlib import Path

import pytest

from meltmark import loto
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _active(store: Store) -> None:
    loto.create_procedure(store, ACTOR, "LOTO-1", "shakeout deck", area="shakeout bay")
    loto.add_energy_source(
        store,
        ACTOR,
        "ES-1",
        "LOTO-1",
        "electrical",
        "MCC-4 breaker 12",
        lock_device="hasp + padlock",
        verification="try-start, meter dead",
    )
    loto.add_energy_source(
        store,
        ACTOR,
        "ES-2",
        "LOTO-1",
        "gravity",
        "deck raised on pins",
        lock_device="safety pins",
        verification="pins seated, load lowered",
    )
    loto.activate_procedure(store, ACTOR, "LOTO-1")


def test_loto_activation_names_incomplete_sources(foundry: Store) -> None:
    loto.create_procedure(foundry, ACTOR, "LOTO-1", "shakeout deck")
    with pytest.raises(ConflictError, match="names no energy sources"):
        loto.activate_procedure(foundry, ACTOR, "LOTO-1")
    loto.add_energy_source(foundry, ACTOR, "ES-1", "LOTO-1", "hydraulic", "pump valve V-2")
    with pytest.raises(ConflictError, match="incomplete: ES-1"):
        loto.activate_procedure(foundry, ACTOR, "LOTO-1")
    completed = loto.complete_energy_source(
        foundry, ACTOR, "ES-1", "valve lockout cover", "gauge at zero, cycle lever"
    )
    assert completed["ready_to_activate"] is True
    assert loto.activate_procedure(foundry, ACTOR, "LOTO-1")["status"] == "active"


def test_loto_sources_freeze_after_activation(foundry: Store) -> None:
    _active(foundry)
    with pytest.raises(ConflictError, match="only in draft"):
        loto.add_energy_source(foundry, ACTOR, "ES-3", "LOTO-1", "thermal", "deck surface")
    procedure = loto.get_procedure(foundry, "LOTO-1")
    assert procedure["energy_kinds"] == ["electrical", "gravity"]


def test_loto_passed_audit_sets_annual_review(foundry: Store) -> None:
    _active(foundry)
    audited = loto.record_audit(
        foundry, ACTOR, "LA-1", "LOTO-1", "ruth", "pass", audited_on="2027-01-01"
    )
    assert audited["reviewed_on"] == "2027-01-01"
    assert audited["next_review_due_on"] == "2028-01-01"
    report = loto.loto_report(foundry, as_of="2028-02-01")
    assert report["active"] == 1
    assert report["never_audited"] == []
    assert [row["code"] for row in report["overdue_reviews"]] == ["LOTO-1"]


def test_loto_failed_audit_keeps_due_date_red(foundry: Store) -> None:
    _active(foundry)
    report = loto.loto_report(foundry, as_of="2027-01-01")
    assert [row["code"] for row in report["never_audited"]] == ["LOTO-1"]
    audited = loto.record_audit(
        foundry, ACTOR, "LA-1", "LOTO-1", "ruth", "fail", audited_on="2027-01-01", findings=2
    )
    assert audited["next_review_due_on"] is None
    assert audited["audits"][0]["findings"] == 2


def test_loto_retire_leaves_active_report(foundry: Store) -> None:
    _active(foundry)
    assert loto.retire_procedure(foundry, ACTOR, "LOTO-1")["status"] == "retired"
    report = loto.loto_report(foundry, as_of="2027-01-01")
    assert report["retired"] == 1
    assert report["never_audited"] == []
    assert [p["code"] for p in loto.list_procedures(foundry, status="retired")] == ["LOTO-1"]


def test_loto_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _active(foundry)
    loto.record_audit(foundry, ACTOR, "LA-1", "LOTO-1", "ruth", "pass", audited_on="2027-01-01")
    with restored(foundry, tmp_path) as fresh:
        procedure = loto.get_procedure(fresh, "LOTO-1")
        assert procedure["status"] == "active"
        assert len(procedure["energy_sources"]) == 2
        assert procedure["audits"][0]["auditor"] == "ruth"
