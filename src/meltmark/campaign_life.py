"""Campaign life: refractory consumption, lining thickness readings,
end-of-campaign criteria, and ending a campaign with its reason."""

from typing import Any

from meltmark import campaigns, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, parse_date


def _active_campaign(store: Store, code: str) -> dict[str, Any]:
    campaign = campaigns.get_campaign(store, code)
    if campaign["status"] != "active":
        raise ConflictError(f"campaign {campaign['code']} has ended")
    return campaign


def record_consumption(
    store: Store,
    actor: str | None,
    code: str,
    campaign_code: str,
    material_code: str,
    use_kind: str,
    mass_g: int,
    used_on: str,
    cost_cents: int | None = None,
) -> dict[str, Any]:
    """Record refractory used on a campaign. Cost defaults to the
    material's per-kg price times mass, exact in milli-cents rounded
    half up to cents; an invoiced cost may override it explicitly."""
    code = clean_code(code, "consumption code")
    use_kind = specs.check_member(use_kind, specs.REFRACTORY_USE_KINDS, "use kind")
    if mass_g <= 0:
        raise ValidationError(f"refractory mass must be positive, got {mass_g} g")
    used_day = parse_date(used_on, "used on")
    with store.audited(actor, "refractory_use", "furnace_campaign", campaign_code) as entry:
        campaign = _active_campaign(store, campaign_code)
        entry.code = campaign["code"]
        material = campaigns.get_refractory(store, material_code)
        if material["status"] != "active":
            raise ConflictError(f"refractory {material['code']} is retired")
        priced = (
            cost_cents
            if cost_cents is not None
            else (mass_g * int(material["cost_cents_per_kg"]) + 500) // 1000
        )
        if priced < 0:
            raise ValidationError(f"consumption cost must not be negative, got {priced}")
        entry.detail = f"{material['code']} {mass_g}g {use_kind}"
        store.insert_unique(
            "INSERT INTO refractory_consumption (code, campaign_id, material_id, "
            "use_kind, mass_g, cost_cents, used_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                campaign["id"],
                material["id"],
                use_kind,
                mass_g,
                priced,
                used_day.isoformat(),
                entry.actor,
                utc_now(),
            ),
            "refractory consumption",
            code,
        )
    return campaigns.get_campaign(store, campaign_code)


def record_lining_reading(
    store: Store,
    actor: str | None,
    code: str,
    campaign_code: str,
    location: str,
    thickness_tenth_mm: int,
    measured_on: str,
    notes: str = "",
) -> dict[str, Any]:
    """Measure lining thickness at one location, in tenths of a
    millimetre so wear rates stay exact integers."""
    code = clean_code(code, "lining reading code")
    location = specs.check_member(location, specs.LINING_LOCATIONS, "lining location")
    if thickness_tenth_mm < 0:
        raise ValidationError(f"thickness must not be negative, got {thickness_tenth_mm}")
    measured_day = parse_date(measured_on, "measured on")
    with store.audited(actor, "lining_reading", "furnace_campaign", campaign_code) as entry:
        campaign = _active_campaign(store, campaign_code)
        entry.code = campaign["code"]
        entry.detail = f"{location} {thickness_tenth_mm / 10:.1f}mm"
        store.insert_unique(
            "INSERT INTO lining_readings (code, campaign_id, location, "
            "thickness_tenth_mm, measured_on, actor, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                campaign["id"],
                location,
                thickness_tenth_mm,
                measured_day.isoformat(),
                entry.actor,
                notes.strip(),
                utc_now(),
            ),
            "lining reading",
            code,
        )
    return lining_status(store, campaign_code)


def lining_status(store: Store, campaign_code: str) -> dict[str, Any]:
    """Latest thickness per location plus wear since the first reading
    at that location, in one windowed query."""
    campaign = campaigns.get_campaign(store, campaign_code)
    rows = store.rows(
        "SELECT location, thickness_tenth_mm AS latest_tenth_mm, "
        "measured_on AS latest_on, first_tenth_mm, readings FROM ("
        "SELECT location, thickness_tenth_mm, measured_on, "
        "FIRST_VALUE(thickness_tenth_mm) OVER ("
        "PARTITION BY location ORDER BY measured_on, id) AS first_tenth_mm, "
        "COUNT(*) OVER (PARTITION BY location) AS readings, "
        "ROW_NUMBER() OVER ("
        "PARTITION BY location ORDER BY measured_on DESC, id DESC) AS rn "
        "FROM lining_readings WHERE campaign_id = ?"
        ") WHERE rn = 1 ORDER BY location",
        (campaign["id"],),
    )
    for row in rows:
        row["wear_tenth_mm"] = row["first_tenth_mm"] - row["latest_tenth_mm"]
    thinnest = min((row["latest_tenth_mm"] for row in rows), default=None)
    return {
        "campaign_code": campaign["code"],
        "locations": rows,
        "thinnest_tenth_mm": thinnest,
        "min_thickness_tenth_mm": campaign["min_thickness_tenth_mm"],
    }
