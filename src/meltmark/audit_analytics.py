"""Audit-trail analytics: who changed what, how often, and
which entities attract the most recorded activity.

The audit trail is the foundry's memory of every mutation.
Reading it back in aggregate shows concentration risk (one
actor performing most changes), churn (entities edited far
more often than their peers) and quiet periods that may mean
work happened outside the system."""

from typing import Any

from meltmark.store import Store
from meltmark.units import grouped_rows, sorted_unique


def audit_rows(store: Store) -> list[dict[str, Any]]:
    """Every audit entry, oldest first."""
    return store.rows(
        "SELECT id, actor, action, entity, entity_code, detail, created_at FROM audit ORDER BY id"
    )


def _share_bp(part: int, whole: int) -> int:
    """One count as basis points of the whole trail."""
    return part * 10_000 // whole if whole else 0


def actor_profiles(store: Store) -> list[dict[str, Any]]:
    """Entries, distinct entities and distinct actions per
    actor, busiest first, with each actor's share of the
    whole trail in basis points."""
    rows = audit_rows(store)
    profiles: list[dict[str, Any]] = []
    for actor, entries in grouped_rows(rows, "actor").items():
        profiles.append(
            {
                "actor": actor,
                "entries": len(entries),
                "share_bp": _share_bp(len(entries), len(rows)),
                "entities": sorted_unique(entries, "entity"),
                "actions": sorted_unique(entries, "action"),
                "first_at": entries[0]["created_at"],
                "last_at": entries[-1]["created_at"],
            }
        )
    profiles.sort(key=lambda p: (-int(p["entries"]), str(p["actor"])))
    return profiles


def entity_profiles(store: Store) -> list[dict[str, Any]]:
    """Entries and distinct business codes per entity kind,
    most-edited first, so churn concentrates visibly."""
    rows = audit_rows(store)
    profiles: list[dict[str, Any]] = []
    for entity, entries in grouped_rows(rows, "entity").items():
        codes = sorted_unique(entries, "entity_code")
        profiles.append(
            {
                "entity": entity,
                "entries": len(entries),
                "share_bp": _share_bp(len(entries), len(rows)),
                "codes": len(codes),
                "entries_per_code_milli": len(entries) * 1000 // len(codes) if codes else 0,
                "actors": sorted_unique(entries, "actor"),
            }
        )
    profiles.sort(key=lambda p: (-int(p["entries"]), str(p["entity"])))
    return profiles


def action_profiles(store: Store) -> list[dict[str, Any]]:
    """Entries per recorded action, commonest first."""
    rows = audit_rows(store)
    profiles: list[dict[str, Any]] = []
    for action, entries in grouped_rows(rows, "action").items():
        profiles.append(
            {
                "action": action,
                "entries": len(entries),
                "share_bp": _share_bp(len(entries), len(rows)),
                "entities": sorted_unique(entries, "entity"),
            }
        )
    profiles.sort(key=lambda p: (-int(p["entries"]), str(p["action"])))
    return profiles


def daily_counts(store: Store) -> list[dict[str, Any]]:
    """Entries per calendar day of the trail, oldest first,
    with the distinct actors active that day."""
    rows = audit_rows(store)
    by_day: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_day.setdefault(str(row["created_at"])[:10], []).append(row)
    return [
        {
            "day": day,
            "entries": len(entries),
            "actors": sorted_unique(entries, "actor"),
        }
        for day, entries in sorted(by_day.items())
    ]


def report(store: Store) -> dict[str, Any]:
    """Audit picture: trail size, concentration in the busiest
    actor, the most-edited entity, and daily activity. A
    single actor above half the trail is named as a
    concentration warning."""
    rows = audit_rows(store)
    actors = actor_profiles(store)
    entities = entity_profiles(store)
    busiest = actors[0] if actors else None
    concentrated = [str(busiest["actor"])] if busiest and int(busiest["share_bp"]) > 5000 else []
    return {
        "entries": len(rows),
        "actors": len(actors),
        "entities": len(entities),
        "busiest_actor": busiest["actor"] if busiest else None,
        "busiest_actor_share_bp": busiest["share_bp"] if busiest else 0,
        "concentrated_actors": concentrated,
        "most_edited_entity": entities[0]["entity"] if entities else None,
        "actor_profiles": actors,
        "entity_profiles": entities,
        "action_profiles": action_profiles(store),
        "daily": daily_counts(store),
    }
