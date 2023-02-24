"""Sand forecast: stock cover at the mold-consumption rate, test
freshness, and in-spec rate per batch. Consumption is dated by its
record timestamp; a batch never consumed has no rate and says so.
Dates are explicit inputs, never the wall clock.
"""

from datetime import timedelta
from typing import Any

from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_date


def stock_cover(store: Store, as_of: str, warn_days: int = 14) -> dict[str, Any]:
    """Days of sand per active batch at its recorded consumption rate,
    soonest run-out first; quarantined and retired batches are listed
    separately by status, not forecast as usable stock."""
    if warn_days < 0:
        raise ValidationError(f"warn days must not be negative, got {warn_days}")
    day = parse_date(as_of, "as of")
    rows = store.rows(
        "SELECT b.code AS batch_code, b.kind, b.status, b.stock_g, "
        "COALESCE(SUM(c.mass_g), 0) AS consumed_g, "
        "MIN(date(c.created_at)) AS first_consumed_on, "
        "COUNT(c.id) AS consumptions "
        "FROM sand_batches b "
        "LEFT JOIN mold_sand_consumption c ON c.batch_id = b.id "
        "GROUP BY b.id ORDER BY b.code"
    )
    batches: list[dict[str, Any]] = []
    for row in rows:
        batch = dict(row)
        batch["cover_days"] = None
        batch["run_out_on"] = None
        batch["low_cover"] = False
        if row["status"] != "active":
            batch["cover_note"] = f"batch is {row['status']}"
        elif int(row["stock_g"]) <= 0:
            batch["cover_note"] = "no stock on hand"
            batch["low_cover"] = True
        elif not row["first_consumed_on"]:
            batch["cover_note"] = "never consumed; no rate"
        else:
            first = parse_date(str(row["first_consumed_on"]), "first consumed on")
            span_days = max((day - first).days, 1)
            per_day_g = int(row["consumed_g"]) // span_days
            batch["span_days"] = span_days
            batch["consumed_per_day_g"] = per_day_g
            if per_day_g:
                cover = int(row["stock_g"]) // per_day_g
                batch["cover_days"] = cover
                batch["run_out_on"] = (day + timedelta(days=cover)).isoformat()
                batch["low_cover"] = cover <= warn_days
                batch["cover_note"] = "at recorded consumption rate"
            else:
                batch["cover_note"] = "consumption rate rounds to zero"
        batches.append(batch)
    batches.sort(
        key=lambda batch: (
            batch["cover_days"] is None,
            int(batch["cover_days"] or 0),
            str(batch["batch_code"]),
        )
    )
    return {
        "as_of": day.isoformat(),
        "warn_days": warn_days,
        "batches": batches,
        "low_cover_count": sum(1 for batch in batches if batch["low_cover"]),
    }


def test_health(store: Store, as_of: str, stale_days: int = 7) -> dict[str, Any]:
    """Per batch: latest test age and verdict, in-spec share over all
    tests. An active batch with no test, a stale test, or a latest
    out-of-spec verdict needs attention before the next mold."""
    if stale_days < 0:
        raise ValidationError(f"stale days must not be negative, got {stale_days}")
    day = parse_date(as_of, "as of")
    rows = store.rows(
        "SELECT b.code AS batch_code, b.status, COUNT(t.id) AS tests, "
        "SUM(CASE WHEN t.verdict = 'in_spec' THEN 1 ELSE 0 END) AS in_spec, "
        "(SELECT t2.verdict FROM sand_tests t2 WHERE t2.batch_id = b.id "
        "ORDER BY t2.tested_at DESC, t2.id DESC LIMIT 1) AS latest_verdict, "
        "(SELECT MAX(date(t3.tested_at)) FROM sand_tests t3 "
        "WHERE t3.batch_id = b.id) AS latest_tested_on "
        "FROM sand_batches b LEFT JOIN sand_tests t ON t.batch_id = b.id "
        "GROUP BY b.id ORDER BY b.code"
    )
    batches: list[dict[str, Any]] = []
    for row in rows:
        batch = dict(row)
        tests = int(row["tests"])
        batch["in_spec_bp"] = int(row["in_spec"] or 0) * 10_000 // tests if tests else None
        batch["latest_age_days"] = None
        batch["needs_attention"] = False
        if row["status"] == "active":
            if not tests:
                batch["needs_attention"] = True
                batch["attention_reason"] = "never tested"
            else:
                latest = parse_date(str(row["latest_tested_on"]), "latest tested on")
                age = (day - latest).days
                batch["latest_age_days"] = age
                if row["latest_verdict"] != "in_spec":
                    batch["needs_attention"] = True
                    batch["attention_reason"] = "latest test out of spec"
                elif age > stale_days:
                    batch["needs_attention"] = True
                    batch["attention_reason"] = "latest test stale"
                else:
                    batch["attention_reason"] = ""
        else:
            batch["attention_reason"] = ""
        batches.append(batch)
    return {
        "as_of": day.isoformat(),
        "stale_days": stale_days,
        "batches": batches,
        "attention_count": sum(1 for batch in batches if batch["needs_attention"]),
    }
