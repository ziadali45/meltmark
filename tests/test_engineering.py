"""Engineering change control: revisions block dead-revision orders,
changes need a second approver, impacts gate implementation."""

import pytest

from meltmark import engineering
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def test_revision_lifecycle_supersedes_previous(foundry: Store) -> None:
    engineering.register_revision(foundry, ACTOR, "REV-PH100-A", "PH-100", "A", "first issue")
    active = engineering.activate_revision(foundry, ACTOR, "REV-PH100-A", "2026-01-01")
    assert active["status"] == "active"
    assert engineering.current_revision(foundry, "PH-100", "2026-06-01")["revision"] == "A"
    engineering.register_revision(foundry, ACTOR, "REV-PH100-B", "PH-100", "B", "bore moved")
    engineering.activate_revision(foundry, ACTOR, "REV-PH100-B", "2026-07-01", "SN-5000")
    old = engineering.get_revision(foundry, "REV-PH100-A")
    assert (old["status"], old["effective_to"], old["superseded_by"]) == (
        "superseded",
        "2026-07-01",
        "B",
    )
    current = engineering.current_revision(foundry, "PH-100", "2026-07-02")
    assert current["revision"] == "B" and current["serial_cut_in"] == "SN-5000"
    with pytest.raises(ConflictError, match="not draft"):
        engineering.activate_revision(foundry, ACTOR, "REV-PH100-B")


def test_superseded_revision_blocks_new_orders(foundry: Store) -> None:
    from meltmark import orders

    engineering.register_revision(foundry, ACTOR, "REV-A", "PH-100", "A")
    engineering.activate_revision(foundry, ACTOR, "REV-A", "2026-01-01")
    engineering.register_revision(foundry, ACTOR, "REV-B", "PH-100", "B")
    engineering.activate_revision(foundry, ACTOR, "REV-B", "2026-07-01")
    with pytest.raises(ConflictError, match="superseded"):
        orders.create_order(
            foundry, ACTOR, "ORD-OLD", "ACME", "GJL250", "PH-100", 1, 1000, 100, revision="A"
        )
    with pytest.raises(ConflictError, match="no registered revision"):
        orders.create_order(
            foundry, ACTOR, "ORD-X", "ACME", "GJL250", "PH-100", 1, 1000, 100, revision="Z"
        )
    placed = orders.create_order(
        foundry, ACTOR, "ORD-NEW", "ACME", "GJL250", "PH-100", 1, 1000, 100, revision="B"
    )
    assert placed["revision"] == "B"
    # Unregistered parts are untouched by the register.
    other = orders.create_order(
        foundry, ACTOR, "ORD-FREE", "ACME", "GJL250", "ZZ-9", 1, 1000, 100, revision="Q"
    )
    assert other["part_number"] == "ZZ-9"
    with pytest.raises(ConflictError, match="activate its successor"):
        engineering.obsolete_revision(foundry, ACTOR, "REV-B")
    assert engineering.obsolete_revision(foundry, ACTOR, "REV-A")["status"] == "obsolete"


def test_change_request_creation_guards(foundry: Store) -> None:
    engineering.register_revision(foundry, ACTOR, "REV-A", "PH-100", "A")
    engineering.activate_revision(foundry, ACTOR, "REV-A", "2026-01-01")
    with pytest.raises(ConflictError, match="targets a draft"):
        engineering.create_change(foundry, ACTOR, "ECR-0", "redo A", "PH-100", "A", "no-op change")
    change = engineering.create_change(
        foundry,
        ACTOR,
        "ECR-1",
        "Move bore 2mm",
        "PH-100",
        "B",
        "customer drawing rev B",
        from_revision="A",
        requested_by="sam",
    )
    assert change["status"] == "draft" and change["allowed_transitions"] == [
        "submitted",
        "cancelled",
    ]
    assert [c["code"] for c in engineering.list_changes(foundry, status="draft")] == ["ECR-1"]
    assert engineering.list_changes(foundry, part_number="PH-100")[0]["to_revision"] == "B"


def test_change_workflow_second_person_decision(foundry: Store) -> None:
    engineering.create_change(
        foundry, ACTOR, "ECR-2", "Wall thickness", "PH-100", "B", "porosity", requested_by="sam"
    )
    impact = engineering.add_impact(
        foundry, ACTOR, "IMP-1", "ECR-2", "inventory", "40 castings at rev A", "use_up", "lee"
    )
    assert impact["change_code"] == "ECR-2" and impact["status"] == "open"
    engineering.transition_change(foundry, ACTOR, "ECR-2", "submitted")
    with pytest.raises(ConflictError, match="cannot decide their own"):
        engineering.transition_change(foundry, ACTOR, "ECR-2", "approved", approved_by="Sam")
    approved = engineering.transition_change(
        foundry,
        ACTOR,
        "ECR-2",
        "approved",
        approved_by="lee",
        effective_from="2026-08-01",
        serial_cut_in="SN-6000",
    )
    assert approved["approved_by"] == "lee" and approved["effective_from"] == "2026-08-01"
    assert engineering.complete_impact(foundry, ACTOR, "IMP-1", "lee")["status"] == "done"
    with pytest.raises(ConflictError, match="already done"):
        engineering.complete_impact(foundry, ACTOR, "IMP-1")


def test_implement_activates_revision_and_supersedes(foundry: Store) -> None:
    engineering.register_revision(foundry, ACTOR, "REV-A", "PH-100", "A")
    engineering.activate_revision(foundry, ACTOR, "REV-A", "2026-01-01")
    engineering.create_change(
        foundry, ACTOR, "ECR-3", "New bore", "PH-100", "B", "drawing", requested_by="sam"
    )
    engineering.add_impact(foundry, ACTOR, "IMP-3", "ECR-3", "pattern", "rework PAT-1", "rework")
    engineering.transition_change(foundry, ACTOR, "ECR-3", "submitted")
    engineering.transition_change(
        foundry, ACTOR, "ECR-3", "approved", approved_by="lee", effective_from="2026-09-01"
    )
    report = engineering.impact_report(foundry, "ECR-3")
    assert report["impacts_open"] == 1 and report["ready_to_implement"] is False
    assert report["by_area"] == {"pattern": 1} and report["by_disposition"] == {"rework": 1}
    with pytest.raises(ConflictError, match="open impacts: IMP-3"):
        engineering.implement_change(foundry, ACTOR, "ECR-3")
    engineering.complete_impact(foundry, ACTOR, "IMP-3", "lee")
    done = engineering.implement_change(foundry, ACTOR, "ECR-3", serial_cut_in="SN-7000")
    assert done["status"] == "implemented" and done["serial_cut_in"] == "SN-7000"
    assert engineering.current_revision(foundry, "PH-100", "2026-09-02")["revision"] == "B"
    assert engineering.get_revision(foundry, "REV-A")["status"] == "superseded"
    assert engineering.impact_report(foundry, "ECR-3")["impacts_open"] == 0


def test_engineering_report_flags_stale_orders(foundry: Store) -> None:
    # ORD-1 (seed) names PH-100 rev A; superseding A makes it stale.
    engineering.register_revision(foundry, ACTOR, "REV-A", "PH-100", "A")
    engineering.activate_revision(foundry, ACTOR, "REV-A", "2026-01-01")
    engineering.register_revision(foundry, ACTOR, "REV-B", "PH-100", "B")
    engineering.activate_revision(foundry, ACTOR, "REV-B", "2026-07-01")
    engineering.create_change(
        foundry, ACTOR, "ECR-4", "Next", "PH-100", "C", "future", requested_by="sam"
    )
    report = engineering.engineering_report(foundry, "2026-12-25")
    assert report["revisions_by_status"] == {"active": 1, "superseded": 1}
    assert report["changes_by_status"] == {"draft": 1}
    stale = report["stale_revision_orders"]
    assert [s["order_code"] for s in stale] == ["ORD-1"]
    assert stale[0]["revision_status"] == "superseded"
    assert report["open_changes"][0]["code"] == "ECR-4"
