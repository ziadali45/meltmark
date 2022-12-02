"""Pattern shop: the lifecycle of patterns and core boxes beyond their
existence as tooling rows — where a tool is stored, what it cost, how it
inspects, what repairs it needed, whether its dimensions still hold, how
many castings it has made, and what each casting must carry of its cost.

A failed inspection puts the tool into maintenance immediately; a tool
with an open repair cannot be recorded as used. Retirement is final and
carries a reason. Money is integer cents; dimensions integer micrometres.
"""

from typing import Any

from meltmark import tooling
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_date, require_non_negative


def set_profile(
    store: Store,
    actor: str | None,
    tooling_code: str,
    storage_location: str = "",
    purchase_cost_cents: int = 0,
    expected_castings: int | None = None,
    acquired_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record or replace a tool's storage and cost profile. Expected
    castings is the amortisation denominator, so it must be positive
    when declared; an undeclared life amortises over actual usage."""
    require_non_negative(purchase_cost_cents, "purchase cost")
    if expected_castings is not None and expected_castings < 1:
        raise ValidationError(f"expected castings must be at least 1, got {expected_castings}")
    acquired = parse_date(acquired_on, "acquired on").isoformat() if acquired_on else None
    with store.audited(actor, "set_profile", "tooling", tooling_code) as entry:
        tool = tooling.get_tooling(store, tooling_code)
        entry.code = tool["code"]
        entry.detail = f"location={storage_location.strip() or '-'}"
        store.conn.execute(
            "INSERT INTO tooling_profiles (tooling_id, storage_location, "
            "purchase_cost_cents, expected_castings, acquired_on, notes) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (tooling_id) DO UPDATE SET "
            "storage_location = excluded.storage_location, "
            "purchase_cost_cents = excluded.purchase_cost_cents, "
            "expected_castings = excluded.expected_castings, "
            "acquired_on = excluded.acquired_on, notes = excluded.notes",
            (
                tool["id"],
                storage_location.strip(),
                purchase_cost_cents,
                expected_castings,
                acquired,
                notes.strip(),
            ),
        )
    return tool_profile(store, tooling_code)


def tool_profile(store: Store, tooling_code: str) -> dict[str, Any]:
    existing = tooling.get_tooling(store, tooling_code)
    profile = store.one(
        "SELECT storage_location, purchase_cost_cents, expected_castings, "
        "acquired_on, notes FROM tooling_profiles WHERE tooling_id = ?",
        (existing["id"],),
    )
    result = dict(existing)
    result["profile"] = profile
    result["storage_location"] = profile["storage_location"] if profile else ""
    return result


def list_by_location(store: Store, location: str | None = None) -> list[dict[str, Any]]:
    """Every tool with its storage location; tools never profiled show an
    empty location rather than disappearing from the shop's view."""
    wanted = location.strip() if location else None
    return store.rows(
        "SELECT t.code, t.kind, t.name, t.status, "
        "COALESCE(p.storage_location, '') AS storage_location, "
        "COALESCE(p.purchase_cost_cents, 0) AS purchase_cost_cents "
        "FROM tooling t LEFT JOIN tooling_profiles p ON p.tooling_id = t.id "
        "WHERE (? IS NULL OR COALESCE(p.storage_location, '') = ?) "
        "ORDER BY storage_location, t.code",
        (wanted, wanted),
    )
