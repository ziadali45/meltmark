"""Sand test trends: is the system sand drifting out of control?

For each active batch the last tests are judged against the batch
limits property by property. A property failing repeatedly, or
moving monotonically toward a limit, is named before it scraps
castings; a batch with no recent test is named too.
"""

from typing import Any

from meltmark.store import Store
from meltmark.units import as_of_date, parse_date

_PROPERTIES = (
    ("moisture_bp", "moisture_min_bp", "moisture_max_bp"),
    ("permeability", "permeability_min", "permeability_max"),
    ("green_strength_dkpa", "green_strength_min_dkpa", "green_strength_max_dkpa"),
    ("clay_bp", "clay_min_bp", "clay_max_bp"),
)


def _drift(values: list[int], low: int, high: int) -> str | None:
    """Monotonic movement of the last three readings toward a limit."""
    if len(values) < 3:
        return None
    first, second, third = values[-3], values[-2], values[-1]
    if first < second < third and third * 10 >= high * 9:
        return "rising_toward_max"
    if first > second > third and third * 10 <= low * 11:
        return "falling_toward_min"
    return None


def sand_trend(store: Store, as_of: str | None = None, recent: int = 8) -> dict[str, Any]:
    day = as_of_date(as_of)
    batches = store.rows("SELECT * FROM sand_batches WHERE status = 'active' ORDER BY code")
    reports = []
    flagged = []
    for batch in batches:
        tests = store.rows(
            "SELECT * FROM sand_tests WHERE batch_id = ? "
            "ORDER BY tested_at DESC, code DESC LIMIT ?",
            (batch["id"], recent),
        )
        tests.reverse()
        properties: dict[str, Any] = {}
        for name, low_key, high_key in _PROPERTIES:
            values = [int(test[name]) for test in tests]
            low, high = int(batch[low_key]), int(batch[high_key])
            failures = sum(1 for value in values if value < low or value > high)
            properties[name] = {
                "latest": values[-1] if values else None,
                "min_limit": low,
                "max_limit": high,
                "failures_in_recent": failures,
                "drift": _drift(values, low, high),
            }
            if failures >= 2 or properties[name]["drift"]:
                flagged.append(f"{batch['code']}:{name}")
        last_tested = tests[-1]["tested_at"][:10] if tests else None
        stale = last_tested is None or (day - parse_date(last_tested, "tested at")).days > 7
        if stale:
            flagged.append(f"{batch['code']}:stale_test")
        reports.append(
            {
                "batch_code": batch["code"],
                "kind": batch["kind"],
                "tests_considered": len(tests),
                "last_tested_on": last_tested,
                "stale": stale,
                "properties": properties,
            }
        )
    return {
        "as_of": day.isoformat(),
        "batches": reports,
        "flagged": sorted(set(flagged)),
    }
