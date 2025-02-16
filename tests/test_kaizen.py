"""Kaizen: savings count only once every action completes."""

from pathlib import Path

import pytest

from meltmark import kaizen
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _suggestion(store: Store, code: str = "KZ-1") -> None:
    kaizen.submit_suggestion(
        store, ACTOR, code, "Shadow board for ladle tools", "quality", "op-1",
        area="melt shop", annual_saving_cents=120_000, submitted_on="2027-01-01",
    )  # fmt: skip


def test_implementation_counts_saving_only_when_done(foundry: Store) -> None:
    _suggestion(foundry)
    with pytest.raises(ConflictError, match="actions need an approved"):
        kaizen.add_action(foundry, ACTOR, "KA-1", "KZ-1", "Build board", "op-2")
    kaizen.decide_suggestion(foundry, ACTOR, "KZ-1", "approved", decided_on="2027-01-05")
    kaizen.add_action(foundry, ACTOR, "KA-1", "KZ-1", "Build board", "op-2", "2027-01-20")
    suggestion = kaizen.add_action(foundry, ACTOR, "KA-2", "KZ-1", "Train crew", "op-3")
    assert suggestion["status"] == "implementing"
    assert suggestion["counted_saving_cents"] == 0
    kaizen.complete_action(foundry, ACTOR, "KA-1", "2027-01-18")
    done = kaizen.complete_action(foundry, ACTOR, "KA-2", "2027-01-25")
    assert done["status"] == "implemented"
    assert done["counted_saving_cents"] == 120_000
    with pytest.raises(ConflictError, match="already done"):
        kaizen.complete_action(foundry, ACTOR, "KA-2")


def test_rejection_needs_reason(foundry: Store) -> None:
    _suggestion(foundry)
    with pytest.raises(ValidationError, match="needs a decision reason"):
        kaizen.decide_suggestion(foundry, ACTOR, "KZ-1", "rejected")
    rejected = kaizen.decide_suggestion(
        foundry, ACTOR, "KZ-1", "rejected", "duplicate of KZ-0", "2027-01-05"
    )
    assert rejected["status"] == "rejected"


def test_report_participation_and_savings(foundry: Store) -> None:
    _suggestion(foundry)
    kaizen.decide_suggestion(foundry, ACTOR, "KZ-1", "approved")
    kaizen.add_action(foundry, ACTOR, "KA-1", "KZ-1", "Build board", "op-2")
    kaizen.complete_action(foundry, ACTOR, "KA-1", "2027-01-20")
    kaizen.submit_suggestion(foundry, ACTOR, "KZ-2", "LED bay lights", "cost", "op-9")
    report = kaizen.kaizen_report(foundry)
    assert report["suggestions"] == 2
    assert report["proposers"] == 2
    assert report["counted_saving_cents"] == 120_000
    assert [s["code"] for s in kaizen.list_suggestions(foundry, category="quality")] == ["KZ-1"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _suggestion(foundry)
    kaizen.decide_suggestion(foundry, ACTOR, "KZ-1", "approved")
    kaizen.add_action(foundry, ACTOR, "KA-1", "KZ-1", "Build board", "op-2")
    kaizen.complete_action(foundry, ACTOR, "KA-1", "2027-01-20")
    with restored(foundry, tmp_path) as fresh:
        suggestion = kaizen.get_suggestion(fresh, "KZ-1")
        assert suggestion["status"] == "implemented"
        assert suggestion["counted_saving_cents"] == 120_000
        assert suggestion["actions"][0]["done_on"] == "2027-01-20"
