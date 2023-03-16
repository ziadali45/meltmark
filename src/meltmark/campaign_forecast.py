"""Campaign life forecast: lining wear rate per location, projected
date the thinnest location reaches its minimum, and heat-rate
projection to the heat limit. Wear is measured between first and
latest readings at each location; a single reading rates nothing and
says so. Dates are explicit inputs, never the wall clock.
"""

from datetime import timedelta
from typing import Any

from meltmark import campaign_life, campaigns
from meltmark.store import Store
from meltmark.units import parse_date


def _location_rates(store: Store, campaign_id: int) -> list[dict[str, Any]]:
    rows = store.rows(
        "SELECT location, COUNT(*) AS readings, "
        "MIN(measured_on) AS first_on, MAX(measured_on) AS latest_on "
        "FROM lining_readings WHERE campaign_id = ? GROUP BY location "
        "ORDER BY location",
        (campaign_id,),
    )
    status = campaign_life.lining_status(store, _campaign_code(store, campaign_id))
    latest = {row["location"]: row for row in status["locations"]}
    rates: list[dict[str, Any]] = []
    for row in rows:
        place = latest[row["location"]]
        first_day = parse_date(str(row["first_on"]), "first measured on")
        latest_day = parse_date(str(row["latest_on"]), "latest measured on")
        span_days = (latest_day - first_day).days
        wear = int(place["wear_tenth_mm"])
        rate_milli = wear * 1000 // span_days if span_days > 0 and wear > 0 else None
        rates.append(
            {
                "location": row["location"],
                "readings": row["readings"],
                "first_on": row["first_on"],
                "latest_on": row["latest_on"],
                "span_days": span_days,
                "first_tenth_mm": place["first_tenth_mm"],
                "latest_tenth_mm": place["latest_tenth_mm"],
                "wear_tenth_mm": wear,
                "wear_per_day_milli_tenth_mm": rate_milli,
            }
        )
    return rates


def _campaign_code(store: Store, campaign_id: int) -> str:
    row = store.one("SELECT code FROM furnace_campaigns WHERE id = ?", (campaign_id,))
    return str(row["code"]) if row else ""


def forecast(store: Store, campaign_code: str, as_of: str) -> dict[str, Any]:
    """Project lining and heat-limit exhaustion for one campaign. The
    binding projection is whichever dated limit arrives first; limits
    without a measurable rate are listed, not guessed."""
    day = parse_date(as_of, "as of")
    campaign = campaigns.get_campaign(store, campaign_code)
    started = parse_date(str(campaign["started_on"]), "started on")
    age_days = max((day - started).days, 0)
    rates = _location_rates(store, int(campaign["id"]))
    minimum = campaign["min_thickness_tenth_mm"]
    projections: list[dict[str, Any]] = []
    for rate in rates:
        entry = dict(rate)
        entry["projected_min_on"] = None
        entry["days_to_minimum"] = None
        if minimum is not None and rate["wear_per_day_milli_tenth_mm"]:
            headroom = int(rate["latest_tenth_mm"]) - int(minimum)
            if headroom <= 0:
                entry["days_to_minimum"] = 0
                entry["projected_min_on"] = day.isoformat()
            else:
                days = -(-headroom * 1000 // int(rate["wear_per_day_milli_tenth_mm"]))
                entry["days_to_minimum"] = days
                entry["projected_min_on"] = (day + timedelta(days=days)).isoformat()
        projections.append(entry)
    heats = int(campaign["heats_in_campaign"])
    heat_limit = campaign["heat_limit"]
    heat_projection: dict[str, Any] = {
        "heats_in_campaign": heats,
        "heat_limit": heat_limit,
        "age_days": age_days,
        "heats_per_day_milli": heats * 1000 // age_days if age_days else None,
        "projected_limit_on": None,
        "days_to_limit": None,
    }
    if heat_limit is not None and heats >= int(heat_limit):
        heat_projection["days_to_limit"] = 0
        heat_projection["projected_limit_on"] = day.isoformat()
    elif heat_limit is not None and heat_projection["heats_per_day_milli"]:
        remaining = int(heat_limit) - heats
        days = -(-remaining * 1000 // int(heat_projection["heats_per_day_milli"]))
        heat_projection["days_to_limit"] = days
        heat_projection["projected_limit_on"] = (day + timedelta(days=days)).isoformat()
    dated = [row["projected_min_on"] for row in projections if row["projected_min_on"]]
    if heat_projection["projected_limit_on"]:
        dated.append(heat_projection["projected_limit_on"])
    return {
        "campaign_code": campaign["code"],
        "furnace_code": campaign["furnace_code"],
        "status": campaign["status"],
        "as_of": day.isoformat(),
        "min_thickness_tenth_mm": minimum,
        "locations": projections,
        "heat_projection": heat_projection,
        "binding_projection_on": min(dated) if dated else None,
        "refractory_cost_cents": campaign["refractory_cost_cents"],
        "cost_per_heat_milli_cents": campaign["cost_per_heat_milli_cents"],
    }
