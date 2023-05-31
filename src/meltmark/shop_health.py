"""Shop health: one dated roll-up of the forecast and audit signals
that need a decision, each section naming its source report so an
operator can drill in. It aggregates; it never recomputes a rule
another module owns.
"""

from typing import Any

from meltmark import (
    campaign_forecast,
    campaigns,
    core_forecast,
    count_trend,
    data_quality,
    sand_forecast,
    spc_trend,
    tooling_forecast,
)
from meltmark.store import Store
from meltmark.units import as_of_date


def _campaign_rows(store: Store, stamp: str) -> list[dict[str, Any]]:
    """Active campaigns with their binding projection, soonest first;
    campaigns without a projection sort last, stated by the null."""
    rows = []
    for campaign in campaigns.list_campaigns(store, status="active"):
        forecast = campaign_forecast.forecast(store, str(campaign["code"]), stamp)
        rows.append(
            {
                "campaign_code": forecast["campaign_code"],
                "furnace_code": forecast["furnace_code"],
                "binding_projection_on": forecast["binding_projection_on"],
            }
        )
    rows.sort(
        key=lambda row: (row["binding_projection_on"] is None, row["binding_projection_on"] or "")
    )
    return rows


def health(store: Store, as_of: str) -> dict[str, Any]:
    """Decision list for one date: overdue tooling inspections, tools
    near exhaustion, low core cover, sand needing attention, active
    campaign binding projections, repeat count offenders, largest SPC
    drift, and data-quality error/warning counts."""
    day = as_of_date(as_of)
    stamp = day.isoformat()
    overdue = tooling_forecast.overdue_inspections(store, stamp)
    fleet = tooling_forecast.fleet_forecast(store, stamp)
    cover = core_forecast.stock_cover(store, stamp)
    sand_health = sand_forecast.test_health(store, stamp)
    sand_cover = sand_forecast.stock_cover(store, stamp)
    offenders = count_trend.repeat_offenders(store)
    drift = spc_trend.drift_report(store)
    audit = data_quality.audit(store, as_of=stamp)
    campaign_rows = _campaign_rows(store, stamp)
    top_drift = drift["series"][0] if drift["series"] else None
    signals = {
        "overdue_inspections": overdue["overdue_count"],
        "tooling_decisions_due": fleet["decision_due_count"],
        "low_core_cover_parts": cover["low_cover_count"],
        "sand_attention_batches": sand_health["attention_count"],
        "low_sand_cover_batches": sand_cover["low_cover_count"],
        "repeat_count_offenders": offenders["offender_count"],
        "data_quality_errors": audit["by_severity"].get("error", 0),
        "data_quality_warnings": audit["by_severity"].get("warning", 0),
    }
    return {
        "as_of": stamp,
        "signals": signals,
        "signal_total": sum(signals.values()),
        "active_campaigns": campaign_rows,
        "top_spc_drift": (
            {
                "series_code": top_drift["series_code"],
                "shift_milli": top_drift.get("shift_milli"),
                "direction": top_drift.get("direction"),
            }
            if top_drift
            else None
        ),
        "sources": [
            "pattern overdue-inspections",
            "pattern fleet-forecast",
            "core-shop cover",
            "sand test-health",
            "sand cover",
            "count offenders",
            "quality run",
            "campaign forecast",
            "spc drift-report",
        ],
    }
