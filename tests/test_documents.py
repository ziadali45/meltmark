"""Document control: approval obsoletes prior revision, links find
current instructions, obsolete usage is refused."""

import pytest

from meltmark import documents
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def test_approval_obsoletes_previous_revision(foundry: Store) -> None:
    documents.create_document(
        foundry, ACTOR, "WI-GRIND-A", "WI-GRIND", "A", "Grinding instruction",
        "work_instruction", owner="sam",
    )  # fmt: skip
    with pytest.raises(ConflictError, match="owner cannot approve"):
        documents.approve_document(foundry, ACTOR, "WI-GRIND-A", "Sam", "APR-0")
    approved = documents.approve_document(
        foundry, ACTOR, "WI-GRIND-A", "lee", "APR-1", decided_on="2026-11-01",
        review_due_on="2027-11-01",
    )  # fmt: skip
    assert approved["status"] == "approved" and approved["effective_from"] == "2026-11-01"
    documents.create_document(
        foundry, ACTOR, "WI-GRIND-B", "WI-GRIND", "B", "Grinding instruction v2",
        "work_instruction", owner="sam",
    )  # fmt: skip
    documents.approve_document(
        foundry, ACTOR, "WI-GRIND-B", "lee", "APR-2", decided_on="2026-12-01"
    )
    assert documents.get_document(foundry, "WI-GRIND-A")["status"] == "obsolete"
    current = documents.current_document(foundry, "WI-GRIND")
    assert current is not None and current["revision"] == "B"
    assert [d["code"] for d in documents.list_documents(foundry, status="approved")] == [
        "WI-GRIND-B"
    ]


def test_links_usage_and_withdrawal(foundry: Store) -> None:
    documents.create_document(
        foundry, ACTOR, "WI-GRIND-A", "WI-GRIND", "A", "Grinding instruction",
        "work_instruction", owner="sam",
    )  # fmt: skip
    documents.approve_document(foundry, ACTOR, "WI-GRIND-A", "lee", "APR-1")
    documents.link_document(foundry, ACTOR, "LNK-1", "WI-GRIND-A", "route_step", "grinding")
    documents.link_document(foundry, ACTOR, "LNK-2", "WI-GRIND-A", "part", "PH-100")
    found = documents.documents_for(foundry, "route_step", "grinding")
    assert [d["code"] for d in found] == ["WI-GRIND-A"]
    usage = documents.record_usage(
        foundry, ACTOR, "USE-1", "WI-GRIND-A", "lee", context="lot LOT-1 grinding"
    )
    assert usage["document_number"] == "WI-GRIND"
    documents.withdraw_document(foundry, ACTOR, "WI-GRIND-A")
    assert documents.documents_for(foundry, "route_step", "grinding") == []
    assert len(documents.documents_for(foundry, "route_step", "grinding", False)) == 1
    with pytest.raises(ConflictError, match="only the approved"):
        documents.record_usage(foundry, ACTOR, "USE-2", "WI-GRIND-A", "lee")
    assert documents.current_document(foundry, "WI-GRIND") is None


def test_document_report_reviews(foundry: Store) -> None:
    documents.create_document(
        foundry, ACTOR, "WI-1", "WI-GRIND", "A", "Grinding", "work_instruction",
        owner="sam", review_due_on="2026-12-01",
    )  # fmt: skip
    documents.approve_document(foundry, ACTOR, "WI-1", "lee", "APR-1")
    documents.create_document(
        foundry, ACTOR, "WI-2", "WI-COAT", "A", "Coating", "work_instruction", owner="sam"
    )
    report = documents.document_report(foundry, "2026-12-25")
    assert report["review_overdue"] == ["WI-1"]
    assert report["drafts_waiting"] == ["WI-2"]
    assert report["numbers_without_current"] == ["WI-COAT"]
    assert report["usage_by_document"][0]["uses"] == 0


def test_documents_for_batches_approvals_and_links(foundry: Store) -> None:
    for suffix, number in (("A", "WI-POUR"), ("B", "WI-MELT")):
        documents.create_document(
            foundry, ACTOR, f"WI-{suffix}", number, "A", f"{number} instruction",
            "work_instruction", owner="sam",
        )  # fmt: skip
        documents.approve_document(foundry, ACTOR, f"WI-{suffix}", "lee", f"APR-{suffix}")
        documents.link_document(
            foundry, ACTOR, f"LNK-{suffix}", f"WI-{suffix}", "route_step", "grinding"
        )
    documents.link_document(foundry, ACTOR, "LNK-X", "WI-A", "part", "PH-200")
    found = documents.documents_for(foundry, "route_step", "grinding")
    assert [doc["code"] for doc in found] == ["WI-B", "WI-A"]
    by_code = {doc["code"]: doc for doc in found}
    assert [a["code"] for a in by_code["WI-A"]["approvals"]] == ["APR-A"]
    assert [link["code"] for link in by_code["WI-A"]["links"]] == ["LNK-X", "LNK-A"]
    assert [link["code"] for link in by_code["WI-B"]["links"]] == ["LNK-B"]
    assert documents.documents_for(foundry, "route_step", "machining") == []
