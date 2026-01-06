"""Quote win/loss analytics: which quotations turn into
orders, and what the decided ones had in common.

A quotation is decided when it is accepted or rejected;
draft, sent, expired and cancelled quotes are pipeline, not
evidence. Win rate is measured over decided quotes only,
by count and by quoted value, and broken down by promised
lead time and quote size so pricing and lead-time policy
can see where work is actually lost."""

from typing import Any

from meltmark.store import Store
from meltmark.units import parse_date

DECIDED = ("accepted", "rejected")


def quote_rows(store: Store) -> list[dict[str, Any]]:
    """Every quotation with its customer, quoted value in
    cents (lines plus tooling charges) and decision lag."""
    rows = store.rows(
        "SELECT q.code, q.status, q.lead_time_days, q.valid_until, "
        "q.decided_at, q.created_at, c.code AS customer_code, "
        "COALESCE(SUM(l.quantity * l.unit_price_cents "
        "+ l.tooling_charge_cents), 0) AS value_cents, "
        "COUNT(l.id) AS lines "
        "FROM quotations q JOIN customers c ON c.id = q.customer_id "
        "LEFT JOIN quote_lines l ON l.quote_id = q.id "
        "GROUP BY q.id ORDER BY q.created_at, q.code"
    )
    for row in rows:
        row["value_cents"] = int(row["value_cents"])
        if row["decided_at"]:
            row["decision_days"] = (
                parse_date(str(row["decided_at"])[:10], "decided date")
                - parse_date(str(row["created_at"])[:10], "created date")
            ).days
        else:
            row["decision_days"] = None
    return rows


def decided(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Accepted and rejected quotes: the win/loss evidence."""
    return [row for row in rows if row["status"] in DECIDED]


def win_rate_bp(rows: list[dict[str, Any]]) -> int | None:
    """Accepted share of decided quotes, by count."""
    evidence = decided(rows)
    if not evidence:
        return None
    won = sum(1 for row in evidence if row["status"] == "accepted")
    return won * 10_000 // len(evidence)


def value_win_rate_bp(rows: list[dict[str, Any]]) -> int | None:
    """Accepted share of decided quoted value."""
    evidence = decided(rows)
    total = sum(int(row["value_cents"]) for row in evidence)
    if not total:
        return None
    won = sum(int(row["value_cents"]) for row in evidence if row["status"] == "accepted")
    return won * 10_000 // total


def lead_time_band(days: int) -> str:
    """Promised lead-time band a quote competes in."""
    if days <= 14:
        return "up_to_2_weeks"
    if days <= 42:
        return "3_to_6_weeks"
    if days <= 84:
        return "7_to_12_weeks"
    return "over_12_weeks"


def value_band(value_cents: int) -> str:
    """Quoted-value band: small, medium, large, major."""
    if value_cents < 100_000:
        return "under_1k"
    if value_cents < 1_000_000:
        return "1k_to_10k"
    if value_cents < 10_000_000:
        return "10k_to_100k"
    return "over_100k"


def band_profiles(
    rows: list[dict[str, Any]], band_of: Any, bands: tuple[str, ...]
) -> list[dict[str, Any]]:
    """Win/loss profile per band, in band order, empty bands
    included so a missing segment is visible."""
    profiles = []
    for band in bands:
        group = [row for row in rows if band_of(row) == band]
        evidence = decided(group)
        profiles.append(
            {
                "band": band,
                "quotes": len(group),
                "decided": len(evidence),
                "accepted": sum(1 for r in evidence if r["status"] == "accepted"),
                "rejected": sum(1 for r in evidence if r["status"] == "rejected"),
                "win_rate_bp": win_rate_bp(group),
                "value_win_rate_bp": value_win_rate_bp(group),
                "quoted_value_cents": sum(int(r["value_cents"]) for r in group),
            }
        )
    return profiles


LEAD_TIME_BANDS = ("up_to_2_weeks", "3_to_6_weeks", "7_to_12_weeks", "over_12_weeks")
VALUE_BANDS = ("under_1k", "1k_to_10k", "10k_to_100k", "over_100k")


def customer_profiles(store: Store) -> list[dict[str, Any]]:
    """Per-customer win/loss profile, most decided value
    first; customers who never decide are still listed."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in quote_rows(store):
        grouped.setdefault(str(row["customer_code"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for customer, rows in grouped.items():
        evidence = decided(rows)
        lags = [int(r["decision_days"]) for r in evidence if r["decision_days"] is not None]
        profiles.append(
            {
                "customer_code": customer,
                "quotes": len(rows),
                "decided": len(evidence),
                "win_rate_bp": win_rate_bp(rows),
                "value_win_rate_bp": value_win_rate_bp(rows),
                "decided_value_cents": sum(int(r["value_cents"]) for r in evidence),
                "mean_decision_days": sum(lags) // len(lags) if lags else None,
                "open_quotes": sum(1 for r in rows if r["status"] in ("draft", "sent")),
            }
        )
    profiles.sort(key=lambda p: (-int(p["decided_value_cents"]), str(p["customer_code"])))
    return profiles


def report(store: Store) -> dict[str, Any]:
    """Win/loss picture: overall rates, lead-time and value
    bands, decision speed and the pipeline still open."""
    rows = quote_rows(store)
    evidence = decided(rows)
    lags = [int(r["decision_days"]) for r in evidence if r["decision_days"] is not None]
    by_status = {
        status: sum(1 for row in rows if row["status"] == status)
        for status in ("draft", "sent", "accepted", "rejected", "expired", "cancelled")
    }
    return {
        "quotes": len(rows),
        "by_status": by_status,
        "decided": len(evidence),
        "win_rate_bp": win_rate_bp(rows),
        "value_win_rate_bp": value_win_rate_bp(rows),
        "mean_decision_days": sum(lags) // len(lags) if lags else None,
        "open_pipeline_value_cents": sum(
            int(r["value_cents"]) for r in rows if r["status"] in ("draft", "sent")
        ),
        "lead_time_bands": band_profiles(
            rows, lambda r: lead_time_band(int(r["lead_time_days"])), LEAD_TIME_BANDS
        ),
        "value_bands": band_profiles(
            rows, lambda r: value_band(int(r["value_cents"])), VALUE_BANDS
        ),
        "never_won_customers": [
            p["customer_code"]
            for p in customer_profiles(store)
            if int(p["decided"]) >= 3 and p["win_rate_bp"] == 0
        ],
    }
