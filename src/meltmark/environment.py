"""Waste and utilities: slag, dust and sand waste quantities with
their disposal route and cost, water and compressed-air usage over
explicit periods, and the environmental report that puts both
against tonnes poured and stated targets.

Mass is integer grams, utility quantity integer milli-units, money
integer cents: intensity figures are exact ratios, not estimates."""

from typing import Any

from meltmark import specs, units
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, require_non_negative, require_positive


def record_waste(
    store: Store,
    actor: str | None,
    code: str,
    stream: str,
    quantity_g: int,
    disposal_method: str,
    disposal_cost_cents: int = 0,
    contractor: str = "",
    manifest_ref: str = "",
    recorded_on: str | None = None,
) -> dict[str, Any]:
    """Record one waste consignment leaving the foundry."""
    code = clean_code(code, "waste record code")
    stream = specs.check_member(stream, specs.WASTE_STREAMS, "waste stream")
    method = specs.check_member(disposal_method, specs.DISPOSAL_METHODS, "disposal method")
    require_positive(quantity_g, "waste quantity")
    require_non_negative(disposal_cost_cents, "disposal cost")
    day = units.date_or_today(recorded_on, "recorded on")
    with store.audited(actor, "record_waste", "waste_record", code) as entry:
        entry.detail = f"{stream} {quantity_g}g via {method}"
        store.insert_unique(
            "INSERT INTO waste_records (code, stream, quantity_g, disposal_method, "
            "disposal_cost_cents, contractor, manifest_ref, recorded_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, stream, quantity_g, method, disposal_cost_cents,
                contractor.strip(), manifest_ref.strip(), day, entry.actor, utc_now(),
            ),
            "waste record",
            code,
        )  # fmt: skip
    return get_waste(store, code)


def get_waste(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM waste_records WHERE code = ?", code, "waste record", "waste record code"
    )
    row["cost_cents_per_tonne"] = (
        int(row["disposal_cost_cents"]) * 1_000_000 // int(row["quantity_g"])
    )
    return row


def list_waste(
    store: Store,
    stream: str | None = None,
    since: str | None = None,
    until: str | None = None,
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM waste_records",
        [
            specs.member_filter("stream = ?", stream, specs.WASTE_STREAMS, "waste stream"),
            ("recorded_on >= ?", units.parse_date(since, "since").isoformat() if since else None),
            ("recorded_on <= ?", units.parse_date(until, "until").isoformat() if until else None),
        ],
        "recorded_on, code",
    )


def record_utility(
    store: Store,
    actor: str | None,
    code: str,
    utility: str,
    quantity_milli: int,
    unit: str,
    period_start: str,
    period_end: str,
    cost_cents: int = 0,
    meter: str = "",
) -> dict[str, Any]:
    """Record utility usage for a period. Overlapping periods for the
    same utility and meter are refused: double-counted usage would
    silently corrupt every intensity figure."""
    code = clean_code(code, "utility reading code")
    utility = specs.check_member(utility, specs.UTILITIES, "utility")
    require_non_negative(quantity_milli, "utility quantity")
    require_non_negative(cost_cents, "utility cost")
    unit = clean_text(unit, "unit")
    start = units.parse_date(period_start, "period start")
    end = units.parse_date(period_end, "period end")
    if end < start:
        raise ValidationError("utility period ends before it starts")
    with store.audited(actor, "record_utility", "utility_reading", code) as entry:
        overlap = store.one(
            "SELECT code FROM utility_readings WHERE utility = ? AND meter = ? "
            "AND period_start <= ? AND period_end >= ?",
            (utility, meter.strip(), end.isoformat(), start.isoformat()),
        )
        if overlap:
            raise ConflictError(f"utility period overlaps reading {overlap['code']} for {utility}")
        entry.detail = f"{utility} {quantity_milli} milli-{unit}"
        store.insert_unique(
            "INSERT INTO utility_readings (code, utility, quantity_milli, unit, "
            "period_start, period_end, cost_cents, meter, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, utility, quantity_milli, unit, start.isoformat(), end.isoformat(),
                cost_cents, meter.strip(), entry.actor, utc_now(),
            ),
            "utility reading",
            code,
        )  # fmt: skip
    return get_utility(store, code)


def get_utility(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM utility_readings WHERE code = ?",
        code,
        "utility reading",
        "utility reading code",
    )


def list_utilities(
    store: Store, utility: str | None = None, since: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM utility_readings",
        [
            specs.member_filter("utility = ?", utility, specs.UTILITIES, "utility"),
            ("period_end >= ?", units.parse_date(since, "since").isoformat() if since else None),
        ],
        "period_start, utility, code",
    )


def set_target(
    store: Store,
    actor: str | None,
    code: str,
    metric: str,
    limit_milli: int,
    unit: str = "",
    period: str = "monthly",
) -> dict[str, Any]:
    """State an environmental target: a monthly ceiling for a waste
    stream (grams) or utility (milli-units), judged in the report."""
    code = clean_code(code, "target code")
    metric = clean_text(metric, "metric").lower()
    if metric not in specs.WASTE_STREAMS and metric not in specs.UTILITIES:
        raise ValidationError(f"metric must be a waste stream or utility, got {metric!r}")
    require_positive(limit_milli, "target limit")
    with store.audited(actor, "set_target", "environmental_target", code) as entry:
        entry.detail = f"{metric} <= {limit_milli} per {period}"
        store.insert_unique(
            "INSERT INTO environmental_targets (code, metric, limit_milli, unit, period, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, metric, limit_milli, unit.strip(), period.strip(), entry.actor, utc_now()),
            "environmental target",
            code,
        )
    return store.by_code(
        "SELECT * FROM environmental_targets WHERE code = ?",
        code,
        "environmental target",
        "target code",
    )


def environmental_report(store: Store, since: str, until: str) -> dict[str, Any]:
    """Waste by stream and disposal route, utilities, intensity per
    tonne of good castings poured in the period, and monthly target
    breaches judged on the period totals."""
    start = units.parse_date(since, "since")
    end = units.parse_date(until, "until")
    if end < start:
        raise ValidationError("report period ends before it starts")
    waste = store.rows(
        "SELECT stream, SUM(quantity_g) AS quantity_g, "
        "SUM(disposal_cost_cents) AS disposal_cost_cents, COUNT(*) AS consignments "
        "FROM waste_records WHERE recorded_on BETWEEN ? AND ? "
        "GROUP BY stream ORDER BY stream",
        (start.isoformat(), end.isoformat()),
    )
    routes = store.rows(
        "SELECT disposal_method, SUM(quantity_g) AS quantity_g FROM waste_records "
        "WHERE recorded_on BETWEEN ? AND ? GROUP BY disposal_method ORDER BY disposal_method",
        (start.isoformat(), end.isoformat()),
    )
    utilities = store.rows(
        "SELECT utility, unit, SUM(quantity_milli) AS quantity_milli, "
        "SUM(cost_cents) AS cost_cents FROM utility_readings "
        "WHERE period_start >= ? AND period_end <= ? "
        "GROUP BY utility, unit ORDER BY utility",
        (start.isoformat(), end.isoformat()),
    )
    poured = store.aggregate(
        "SELECT COALESCE(SUM(good_g), 0) AS good_g FROM heats "
        "WHERE status = 'poured' AND substr(created_at, 1, 10) BETWEEN ? AND ?",
        (start.isoformat(), end.isoformat()),
    )
    good_g = int(poured["good_g"])
    total_waste_g = sum(int(row["quantity_g"]) for row in waste)
    targets = []
    actuals = {row["stream"]: int(row["quantity_g"]) for row in waste}
    actuals.update({row["utility"]: int(row["quantity_milli"]) for row in utilities})
    for target in store.rows("SELECT * FROM environmental_targets ORDER BY metric"):
        actual = actuals.get(target["metric"], 0)
        targets.append(
            {
                "metric": target["metric"],
                "limit_milli": target["limit_milli"],
                "actual": actual,
                "breached": actual > int(target["limit_milli"]),
            }
        )
    return {
        "since": start.isoformat(),
        "until": end.isoformat(),
        "waste_by_stream": waste,
        "waste_by_route": routes,
        "total_waste_g": total_waste_g,
        "disposal_cost_cents": sum(int(r["disposal_cost_cents"]) for r in waste),
        "utilities": utilities,
        "good_castings_g": good_g,
        "waste_g_per_tonne_good": total_waste_g * 1_000_000 // good_g if good_g else None,
        "targets": targets,
        "targets_breached": [t["metric"] for t in targets if t["breached"]],
    }
