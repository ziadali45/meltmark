"""Core shop forecast: stock cover at the issue rate, yield by machine
and recipe, and assembly-check pass rate. Cover uses dated issues
only; a part never issued has no rate and says so instead of dividing
by an invented one. Dates are explicit inputs.
"""

from datetime import timedelta
from typing import Any

from meltmark import core_inventory
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_date


def stock_cover(store: Store, as_of: str, warn_days: int = 7) -> dict[str, Any]:
    """Days of core stock per part at its recorded issue rate, soonest
    run-out first. Negative or zero stock is already out, not a rate."""
    if warn_days < 0:
        raise ValidationError(f"warn days must not be negative, got {warn_days}")
    day = parse_date(as_of, "as of")
    issues = {
        row["part_number"]: row
        for row in store.rows(
            "SELECT part_number, SUM(quantity) AS issued, "
            "MIN(issued_on) AS first_issued_on FROM core_issues "
            "GROUP BY part_number"
        )
    }
    parts: list[dict[str, Any]] = []
    for stock in core_inventory.core_inventory(store):
        part = dict(stock)
        rate = issues.get(stock["part_number"])
        part["cover_days"] = None
        part["run_out_on"] = None
        part["low_cover"] = False
        if int(stock["on_hand"]) <= 0:
            part["cover_note"] = "no stock on hand"
            part["low_cover"] = True
        elif rate is None:
            part["cover_note"] = "never issued; no rate"
        else:
            first = parse_date(str(rate["first_issued_on"]), "first issued on")
            span_days = max((day - first).days, 1)
            per_day_milli = int(rate["issued"]) * 1000 // span_days
            part["issued_per_day_milli"] = per_day_milli
            part["span_days"] = span_days
            if per_day_milli:
                cover = int(stock["on_hand"]) * 1000 // per_day_milli
                part["cover_days"] = cover
                part["run_out_on"] = (day + timedelta(days=cover)).isoformat()
                part["low_cover"] = cover <= warn_days
                part["cover_note"] = "at recorded issue rate"
            else:
                part["cover_note"] = "issue rate rounds to zero"
        parts.append(part)
    parts.sort(
        key=lambda part: (
            part["cover_days"] is None,
            int(part["cover_days"] or 0),
            str(part["part_number"]),
        )
    )
    return {
        "as_of": day.isoformat(),
        "warn_days": warn_days,
        "parts": parts,
        "low_cover_count": sum(1 for part in parts if part["low_cover"]),
    }


def yield_by(store: Store, dimension: str) -> dict[str, Any]:
    """Good-core yield grouped by machine or recipe, worst first.
    Production without the dimension recorded groups as unrecorded,
    never silently dropped."""
    columns = {"machine": "m.code", "recipe": "r.code"}
    if dimension not in columns:
        raise ValidationError(f"dimension must be machine or recipe, got {dimension!r}")
    rows = store.rows(
        f"SELECT COALESCE({columns[dimension]}, 'unrecorded') AS grp, "
        "SUM(p.quantity_good) AS good, SUM(p.quantity_scrap) AS scrap, "
        "COUNT(*) AS batches FROM core_production p "
        "LEFT JOIN core_machines m ON m.id = p.machine_id "
        "LEFT JOIN core_recipes r ON r.id = p.recipe_id "
        "GROUP BY grp ORDER BY grp"
    )
    for row in rows:
        total = int(row["good"]) + int(row["scrap"])
        row["yield_bp"] = int(row["good"]) * 10_000 // total if total else None
        row["dimension"] = dimension
    rows.sort(key=lambda row: (row["yield_bp"] is None, row["yield_bp"] or 0, str(row["grp"])))
    return {"dimension": dimension, "groups": rows}


def assembly_pass_rate(store: Store) -> dict[str, Any]:
    """Assembly checks passed over all checks, overall and by part:
    a mold found short of cores is a line-stop risk, so failures are
    listed by part worst first."""
    rows = store.rows(
        "SELECT part_number, COUNT(*) AS checks, "
        "SUM(CASE WHEN verdict = 'pass' THEN 1 ELSE 0 END) AS passed "
        "FROM core_assembly_checks GROUP BY part_number ORDER BY part_number"
    )
    total = sum(int(row["checks"]) for row in rows)
    passed = sum(int(row["passed"]) for row in rows)
    for row in rows:
        row["pass_bp"] = int(row["passed"]) * 10_000 // int(row["checks"])
    rows.sort(key=lambda row: (int(row["pass_bp"]), str(row["part_number"])))
    return {
        "checks": total,
        "passed": passed,
        "pass_bp": passed * 10_000 // total if total else None,
        "by_part": rows,
    }
