"""Heat sequencing: order planned heats on each furnace to minimise
alloy changeovers and temperature swings.

Every alloy switch on a furnace costs a flush/transition heat's worth
of time and risks cross-contamination; sequencing same-alloy heats
together, then by melt temperature, cuts switches to the number of
distinct alloys minus one. The report prices the current planned
order against the proposed sequence in changeover minutes and checks
lining life and furnace capacity along the way.
"""

from itertools import pairwise
from typing import Any

from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import require_positive

# Minutes lost to an alloy changeover (flush, chemistry re-aim, hold).
CHANGEOVER_MINUTES = 45
# Extra minutes per 100C of melt-temperature swing between heats.
SWING_MINUTES_PER_100C = 10


def _planned_heats(store: Store, furnace_code: str | None) -> list[dict[str, Any]]:
    return store.rows(
        "SELECT h.code, h.created_at, f.code AS furnace_code, f.capacity_g, "
        "f.lining_heats, f.lining_limit, a.code AS alloy_code, a.family, "
        "a.melt_temp_c, COALESCE(SUM(c.mass_g), 0) AS charge_g "
        "FROM heats h JOIN furnaces f ON f.id = h.furnace_id "
        "JOIN alloys a ON a.id = h.alloy_id "
        "LEFT JOIN charge_lines c ON c.heat_id = h.id "
        "WHERE h.status = 'planned' AND (? IS NULL OR f.code = ?) "
        "GROUP BY h.id ORDER BY f.code, h.created_at, h.code",
        (furnace_code, furnace_code),
    )


def _sequence_cost(heats: list[dict[str, Any]]) -> dict[str, int]:
    """Changeovers and swing minutes for one furnace's heat order."""
    changeovers = 0
    swing_minutes = 0
    for previous, current in pairwise(heats):
        if previous["alloy_code"] != current["alloy_code"]:
            changeovers += 1
            prev_temp = previous["melt_temp_c"] or 0
            curr_temp = current["melt_temp_c"] or 0
            swing_minutes += abs(int(curr_temp) - int(prev_temp)) * SWING_MINUTES_PER_100C // 100
    return {
        "changeovers": changeovers,
        "changeover_minutes": changeovers * CHANGEOVER_MINUTES,
        "swing_minutes": swing_minutes,
        "total_minutes": changeovers * CHANGEOVER_MINUTES + swing_minutes,
    }


def sequence_report(store: Store, furnace_code: str | None = None) -> dict[str, Any]:
    """Current planned order vs proposed sequence, per furnace."""
    heats = _planned_heats(store, furnace_code)
    by_furnace: dict[str, list[dict[str, Any]]] = {}
    for heat in heats:
        by_furnace.setdefault(str(heat["furnace_code"]), []).append(heat)
    furnaces: list[dict[str, Any]] = []
    for code in sorted(by_furnace):
        current = by_furnace[code]
        proposed = sorted(
            current,
            key=lambda h: (
                str(h["family"]),
                int(h["melt_temp_c"] or 0),
                str(h["alloy_code"]),
                str(h["code"]),
            ),
        )
        current_cost = _sequence_cost(current)
        proposed_cost = _sequence_cost(proposed)
        first = current[0]
        lining_limit = first["lining_limit"]
        lining_remaining = (
            int(lining_limit) - int(first["lining_heats"]) if lining_limit is not None else None
        )
        over_capacity = [
            str(h["code"]) for h in current if int(h["charge_g"]) > int(h["capacity_g"])
        ]
        furnaces.append(
            {
                "furnace_code": code,
                "planned_heats": len(current),
                "distinct_alloys": len({h["alloy_code"] for h in current}),
                "current_order": [str(h["code"]) for h in current],
                "proposed_order": [str(h["code"]) for h in proposed],
                "current": current_cost,
                "proposed": proposed_cost,
                "minutes_saved": current_cost["total_minutes"] - proposed_cost["total_minutes"],
                "lining_remaining_heats": lining_remaining,
                "lining_shortfall": (
                    max(0, len(current) - lining_remaining)
                    if lining_remaining is not None
                    else None
                ),
                "over_capacity_heats": over_capacity,
                "total_charge_g": sum(int(h["charge_g"]) for h in current),
            }
        )
    return {
        "furnaces": furnaces,
        "planned_heats": sum(int(f["planned_heats"]) for f in furnaces),
        "minutes_saved": sum(int(f["minutes_saved"]) for f in furnaces),
    }


def campaign_plan(store: Store, furnace_code: str, heats_per_day: int) -> dict[str, Any]:
    """Days to clear a furnace's planned heats at a daily rate, with
    changeover time converted to lost heats."""
    require_positive(heats_per_day, "heats per day")
    report = sequence_report(store, furnace_code)
    if not report["furnaces"]:
        raise ValidationError(f"furnace {furnace_code} has no planned heats")
    furnace = report["furnaces"][0]
    planned = int(furnace["planned_heats"])
    days = (planned + heats_per_day - 1) // heats_per_day
    return {
        "furnace_code": furnace_code,
        "planned_heats": planned,
        "heats_per_day": heats_per_day,
        "days_to_clear": days,
        "proposed_order": furnace["proposed_order"],
        "changeover_minutes_proposed": furnace["proposed"]["total_minutes"],
        "minutes_saved_vs_current": furnace["minutes_saved"],
        "lining_remaining_heats": furnace["lining_remaining_heats"],
        "lining_shortfall": furnace["lining_shortfall"],
    }
