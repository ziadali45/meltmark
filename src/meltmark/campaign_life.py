"""Campaign life: refractory consumption, lining thickness readings,
end-of-campaign criteria, and ending a campaign with its reason."""

from typing import Any

from meltmark import campaigns, furnaces, heats, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import as_of_date, clean_code, parse_date, parse_moment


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


def end_criteria(store: Store, campaign_code: str, as_of: str | None = None) -> dict[str, Any]:
    """Judge a campaign against its declared end criteria: heat limit,
    minimum lining thickness, and maximum age. Each criterion reports
    its measured value, limit, and whether it has tripped."""
    campaign = campaigns.get_campaign(store, campaign_code)
    today = as_of_date(as_of)
    started = parse_date(campaign["started_on"], "started on")
    age_days = (today - started).days
    lining = lining_status(store, campaign_code)
    thinnest = lining["thinnest_tenth_mm"]
    declared = [
        ("heat_limit", campaign["heats_in_campaign"], campaign["heat_limit"], True),
        ("lining_thin", thinnest, campaign["min_thickness_tenth_mm"], False),
        ("age", age_days, campaign["max_days"], True),
    ]
    criteria: list[dict[str, Any]] = []
    for name, measured, limit, trips_above in declared:
        if limit is None:
            continue
        if measured is None:
            tripped = False
        elif trips_above:
            tripped = measured >= limit
        else:
            tripped = measured <= limit
        criteria.append(
            {"criterion": name, "measured": measured, "limit": limit, "tripped": tripped}
        )
    return {
        "campaign_code": campaign["code"],
        "furnace_code": campaign["furnace_code"],
        "status": campaign["status"],
        "age_days": age_days,
        "heats_in_campaign": campaign["heats_in_campaign"],
        "criteria": criteria,
        "should_end": any(row["tripped"] for row in criteria),
    }


def end_campaign(
    store: Store,
    actor: str | None,
    campaign_code: str,
    ended_on: str,
    reason: str,
    notes: str = "",
) -> dict[str, Any]:
    """End a campaign, snapshotting the lining counter so its heat count
    and cost per heat freeze at the values the lining actually reached."""
    reason = specs.check_member(reason, specs.CAMPAIGN_END_REASONS, "end reason")
    ended_day = parse_date(ended_on, "ended on")
    with store.audited(actor, "end_campaign", "furnace_campaign", campaign_code) as entry:
        campaign = _active_campaign(store, campaign_code)
        entry.code = campaign["code"]
        entry.detail = f"reason={reason}" + (f" {notes.strip()}" if notes.strip() else "")
        if ended_day.isoformat() < campaign["started_on"]:
            raise ValidationError(
                f"campaign {campaign['code']} cannot end {ended_day} "
                f"before it started {campaign['started_on']}"
            )
        store.conn.execute(
            "UPDATE furnace_campaigns SET status = 'ended', ended_on = ?, "
            "end_reason = ?, end_lining_heats = ? WHERE id = ?",
            (
                ended_day.isoformat(),
                reason,
                campaign["furnace_lining_heats"],
                campaign["id"],
            ),
        )
    return campaigns.get_campaign(store, campaign_code)


def record_power_reading(
    store: Store,
    actor: str | None,
    code: str,
    furnace_code: str,
    kind: str,
    recorded_at: str,
    heat_code: str | None = None,
    voltage_v: int | None = None,
    current_tenth_a: int | None = None,
    power_tenth_kw: int | None = None,
    frequency_hz: int | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record an induction coil / power-supply reading. At least one
    measured value is required; an empty reading is not evidence."""
    code = clean_code(code, "power reading code")
    kind = specs.check_member(kind, specs.POWER_READING_KINDS, "power reading kind")
    moment = parse_moment(recorded_at, "recorded at")
    measured = (voltage_v, current_tenth_a, power_tenth_kw, frequency_hz)
    if all(value is None for value in measured):
        raise ValidationError("a power reading needs at least one measured value")
    for label, value in zip(("voltage", "current", "power", "frequency"), measured, strict=True):
        if value is not None and value < 0:
            raise ValidationError(f"{label} must not be negative, got {value}")
    with store.audited(actor, "power_reading", "furnace", furnace_code) as entry:
        furnace = furnaces.get_furnace(store, furnace_code)
        entry.code = furnace["code"]
        entry.detail = f"{kind} {code}"
        heat_id: int | None = None
        if heat_code:
            heat_id = heats.get_heat(store, heat_code)["id"]
        store.insert_unique(
            "INSERT INTO power_readings (code, furnace_id, heat_id, kind, "
            "voltage_v, current_tenth_a, power_tenth_kw, frequency_hz, "
            "recorded_at, actor, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                furnace["id"],
                heat_id,
                kind,
                voltage_v,
                current_tenth_a,
                power_tenth_kw,
                frequency_hz,
                moment.isoformat(),
                entry.actor,
                notes.strip(),
                utc_now(),
            ),
            "power reading",
            code,
        )
    return get_power_reading(store, code)


def get_power_reading(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "power reading code")
    return store.one_or_raise(
        "SELECT p.*, f.code AS furnace_code, h.code AS heat_code "
        "FROM power_readings p JOIN furnaces f ON f.id = p.furnace_id "
        "LEFT JOIN heats h ON h.id = p.heat_id WHERE p.code = ?",
        (cleaned,),
        "power reading",
        cleaned,
    )
