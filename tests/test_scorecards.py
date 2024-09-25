"""Customer scorecards: publish gates on completeness and weights,
weighted grade, trend and overdue actions."""

from pathlib import Path

import pytest

from meltmark import scorecards
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip

_WEIGHTS = {"delivery": 3_000, "quality": 3_000, "price": 1_500,
            "service": 1_500, "responsiveness": 1_000}  # fmt: skip


def _card(store: Store, code: str, period: str, score: int) -> None:
    scorecards.create_scorecard(store, ACTOR, code, "ACME", period)
    for index, (metric, weight) in enumerate(_WEIGHTS.items(), start=1):
        scorecards.set_metric(store, ACTOR, f"{code}-M{index}", code, metric, score, weight)


def test_publish_gates(foundry: Store) -> None:
    scorecards.create_scorecard(foundry, ACTOR, "SC-1", "ACME", "2027-01")
    with pytest.raises(ConflictError, match="missing metrics"):
        scorecards.publish_scorecard(foundry, ACTOR, "SC-1")
    _card(foundry, "SC-2", "2027-02", 9_200)
    published = scorecards.publish_scorecard(foundry, ACTOR, "SC-2", "2027-03-05")
    assert published["weighted_score_bp"] == 9_200
    assert published["grade"] == "A"
    with pytest.raises(ConflictError, match="frozen"):
        scorecards.set_metric(foundry, ACTOR, "SC-2-M9", "SC-2", "delivery", 5_000, 3_000)


def test_weights_must_sum(foundry: Store) -> None:
    scorecards.create_scorecard(foundry, ACTOR, "SC-1", "ACME", "2027-01")
    for index, metric in enumerate(_WEIGHTS, start=1):
        scorecards.set_metric(foundry, ACTOR, f"M-{index}", "SC-1", metric, 8_000, 1_000)
    with pytest.raises(ConflictError, match="weights sum"):
        scorecards.publish_scorecard(foundry, ACTOR, "SC-1")


def test_trend_and_report(foundry: Store) -> None:
    _card(foundry, "SC-1", "2027-01", 8_000)
    scorecards.publish_scorecard(foundry, ACTOR, "SC-1", "2027-02-05")
    _card(foundry, "SC-2", "2027-02", 8_500)
    scorecards.publish_scorecard(foundry, ACTOR, "SC-2", "2027-03-05")
    scorecards.add_action(foundry, ACTOR, "ACT-1", "SC-2", "Improve OTIF",
                          owner="sales", due_on="2027-03-01")  # fmt: skip
    trend = scorecards.customer_trend(foundry, "ACME")
    assert [s["period"] for s in trend["series"]] == ["2027-01", "2027-02"]
    assert trend["latest_delta_bp"] == 500
    report = scorecards.scorecard_report(foundry, as_of="2027-03-10")
    assert report["latest_by_customer"][0]["grade"] == "B"
    assert [a["code"] for a in report["overdue_actions"]] == ["ACT-1"]
    closed = scorecards.close_action(foundry, ACTOR, "ACT-1", "done", "OTIF review held")
    assert closed["actions"][0]["status"] == "done"


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _card(foundry, "SC-1", "2027-01", 9_000)
    scorecards.publish_scorecard(foundry, ACTOR, "SC-1", "2027-02-05")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        card = scorecards.get_scorecard(fresh, "SC-1")
        assert card["status"] == "published"
        assert card["grade"] == "A"
    finally:
        fresh.close()


def test_list_scorecards_batches_metrics_and_actions(foundry: Store) -> None:
    _card(foundry, "SC-1", "2027-01", 8_000)
    scorecards.create_scorecard(foundry, ACTOR, "SC-2", "ACME", "2027-02")
    scorecards.add_action(foundry, ACTOR, "ACT-1", "SC-1", "Improve OTIF", due_on="2027-03-01")
    cards = {card["code"]: card for card in scorecards.list_scorecards(foundry, "ACME")}
    assert cards["SC-1"]["weighted_score_bp"] == 8_000
    assert cards["SC-1"]["grade"] == "B"
    assert len(cards["SC-1"]["metrics"]) == 5
    assert [action["code"] for action in cards["SC-1"]["actions"]] == ["ACT-1"]
    assert cards["SC-2"]["metrics"] == []
    assert cards["SC-2"]["weighted_score_bp"] is None
    assert cards["SC-2"]["customer_code"] == "ACME"
