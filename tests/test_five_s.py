"""5S audits: total and weakest pillar derive from pillar scores."""

from pathlib import Path

import pytest

from meltmark import five_s, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _audit(store: Store, code: str = "FS-1") -> None:
    five_s.create_audit(store, ACTOR, code, "melt shop", "aud-1", audited_on="2027-01-01")


def _score_all(store: Store, scores: list[int]) -> None:
    for index, (pillar, score) in enumerate(zip(specs.FIVE_S_PILLARS, scores, strict=True)):
        five_s.record_score(store, ACTOR, f"FSS-{index}", "FS-1", pillar, score)


def test_total_bp_and_weakest_derive(foundry: Store) -> None:
    _audit(foundry)
    _score_all(foundry, [5, 4, 3, 4, 4])
    closed = five_s.close_audit(foundry, ACTOR, "FS-1")
    assert closed["total_score"] == 20
    assert closed["score_bp"] == 8_000
    assert closed["meets_target"] is True
    assert closed["weakest_pillar"] == "shine"


def test_close_needs_every_pillar_once(foundry: Store) -> None:
    _audit(foundry)
    five_s.record_score(foundry, ACTOR, "FSS-1", "FS-1", "sort", 4)
    with pytest.raises(ConflictError, match="already scores sort"):
        five_s.record_score(foundry, ACTOR, "FSS-2", "FS-1", "sort", 3)
    with pytest.raises(ConflictError, match="missing pillar scores"):
        five_s.close_audit(foundry, ACTOR, "FS-1")
    with pytest.raises(ValidationError, match=r"0\.\.5"):
        five_s.record_score(foundry, ACTOR, "FSS-3", "FS-1", "shine", 6)


def test_report_weakest_pillar_across_audits(foundry: Store) -> None:
    _audit(foundry)
    _score_all(foundry, [5, 4, 2, 4, 4])
    five_s.close_audit(foundry, ACTOR, "FS-1")
    report = five_s.five_s_report(foundry)
    assert report["closed"] == 1
    assert report["avg_total_milli"] == 19_000
    assert report["weakest_pillar"] == {"pillar": "shine", "avg_milli": 2_000}
    assert report["by_area"][0]["avg_score_bp"] == 7_600
    assert [a["code"] for a in five_s.list_audits(foundry, area="melt shop")] == ["FS-1"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _audit(foundry)
    _score_all(foundry, [4, 4, 4, 4, 4])
    five_s.close_audit(foundry, ACTOR, "FS-1")
    with restored(foundry, tmp_path) as fresh:
        audit = five_s.get_audit(fresh, "FS-1")
        assert audit["total_score"] == 20
        assert audit["scored_pillars"] == 5
