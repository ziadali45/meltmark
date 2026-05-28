"""Audit analytics: concentration, churn and daily activity
over the recorded trail."""

from meltmark import audit_analytics
from meltmark.store import Store


def _seed(store: Store) -> None:
    rows = [
        ("sam", "create", "alloy", "GJL250", "2026-01-01T09:00:00+00:00"),
        ("sam", "create", "customer", "ACME", "2026-01-01T10:00:00+00:00"),
        ("sam", "update", "alloy", "GJL250", "2026-01-02T09:00:00+00:00"),
        ("lee", "create", "alloy", "GJS400", "2026-01-02T11:00:00+00:00"),
    ]
    for actor, action, entity, code, at in rows:
        store.conn.execute(
            "INSERT INTO audit (actor, action, entity, entity_code, detail, created_at) "
            "VALUES (?, ?, ?, ?, '', ?)",
            (actor, action, entity, code, at),
        )
    store.conn.commit()


def test_actor_concentration(store: Store) -> None:
    _seed(store)
    report = audit_analytics.report(store)
    assert report["entries"] == 4
    assert report["busiest_actor"] == "sam"
    assert report["busiest_actor_share_bp"] == 7500
    assert report["concentrated_actors"] == ["sam"]
    assert report["most_edited_entity"] == "alloy"


def test_profiles_and_daily(store: Store) -> None:
    _seed(store)
    actors = audit_analytics.actor_profiles(store)
    assert actors[0]["entities"] == ["alloy", "customer"]
    entities = audit_analytics.entity_profiles(store)
    assert entities[0]["codes"] == 2
    assert entities[0]["entries_per_code_milli"] == 1500
    actions = audit_analytics.action_profiles(store)
    assert actions[0]["action"] == "create"
    daily = audit_analytics.daily_counts(store)
    assert [d["entries"] for d in daily] == [2, 2]
    assert daily[1]["actors"] == ["lee", "sam"]


def test_empty_trail(store: Store) -> None:
    report = audit_analytics.report(store)
    assert report["entries"] == 0
    assert report["busiest_actor"] is None
    assert report["concentrated_actors"] == []
