"""Refractory lining campaigns: the life of a furnace or ladle lining
from installation to reline. A campaign rates the lining in heats and
millimetres; wear checks measure zones against the minimum thickness,
patches buy declared extra heats, and the campaign report prices the
lining per heat actually served. Heats served come from the asset's
own lining counter, never from a second tally kept here."""

from typing import Any

from meltmark import furnaces, ladles, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, parse_date, require_positive


def _asset_heats(store: Store, asset_kind: str, asset_code: str) -> int:
    if asset_kind == "furnace":
        return int(furnaces.get_furnace(store, asset_code)["lining_heats"])
    return int(ladles.get_ladle(store, asset_code)["lining_heats"])


def _campaign_row(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM lining_campaigns WHERE code = ?",
        clean_code(code, "campaign code"),
        "lining campaign",
        "campaign code",
    )


def _active_campaign(store: Store, asset_kind: str, asset_code: str) -> dict[str, Any] | None:
    return store.one(
        "SELECT * FROM lining_campaigns WHERE asset_kind = ? AND asset_code = ? "
        "AND status = 'active' ORDER BY id DESC LIMIT 1",
        (asset_kind, asset_code),
    )


def _decorate(store: Store, row: dict[str, Any]) -> dict[str, Any]:
    result = dict(row)
    served = _asset_heats(store, row["asset_kind"], row["asset_code"]) - int(
        row["heats_at_install"]
    )
    patches = store.aggregate(
        "SELECT COUNT(*) AS n, COALESCE(SUM(life_extension_heats), 0) AS ext, "
        "COALESCE(SUM(cost_cents), 0) AS cost FROM lining_patches WHERE campaign_id = ?",
        (row["id"],),
    )
    result["heats_served"] = max(served, 0)
    result["patch_count"] = int(patches["n"])
    result["life_extension_heats"] = int(patches["ext"])
    result["patch_cost_cents"] = int(patches["cost"])
    rated = int(row["rated_heats"]) + int(patches["ext"])
    result["effective_rated_heats"] = rated
    result["life_used_bp"] = (
        min(result["heats_served"] * 10_000 // rated, 10_000) if rated else 10_000
    )
    result["heats_remaining"] = max(rated - result["heats_served"], 0)
    return result


def start_campaign(
    store: Store,
    actor: str | None,
    code: str,
    asset_kind: str,
    asset_code: str,
    material: str,
    rated_heats: int,
    initial_thickness_mm: int,
    min_thickness_mm: int,
    *,
    installed_on: str | None = None,
    install_cost_cents: int = 0,
) -> dict[str, Any]:
    """Open a lining campaign. One active campaign per asset: a second
    start while the old lining still runs would split the wear record."""
    kind = specs.check_member(asset_kind, specs.LINING_ASSET_KINDS, "asset kind")
    lining_material = specs.check_member(material, specs.LINING_MATERIALS, "material")
    asset = clean_code(asset_code, "asset code")
    require_positive(rated_heats, "rated heats")
    require_positive(initial_thickness_mm, "initial thickness")
    require_positive(min_thickness_mm, "minimum thickness")
    if min_thickness_mm >= initial_thickness_mm:
        raise ValidationError("minimum thickness must be below initial thickness")
    if install_cost_cents < 0:
        raise ValidationError("install cost cannot be negative")
    day = parse_date(installed_on, "installed on") if installed_on else None
    heats_now = _asset_heats(store, kind, asset)
    if _active_campaign(store, kind, asset) is not None:
        raise ConflictError(f"{kind} {asset} already has an active lining campaign")
    store.insert_audited(
        actor,
        "lining_campaign",
        clean_code(code, "campaign code"),
        f"{kind} {asset} {lining_material} rated {rated_heats} heats",
        "lining_campaigns",
        {
            "code": clean_code(code, "campaign code"),
            "asset_kind": kind,
            "asset_code": asset,
            "material": lining_material,
            "installed_on": day.isoformat() if day else utc_now()[:10],
            "rated_heats": rated_heats,
            "heats_at_install": heats_now,
            "min_thickness_mm": min_thickness_mm,
            "initial_thickness_mm": initial_thickness_mm,
            "install_cost_cents": install_cost_cents,
        },
        "lining campaign",
    )
    return get_campaign(store, code)


def get_campaign(store: Store, code: str) -> dict[str, Any]:
    row = _campaign_row(store, code)
    result = _decorate(store, row)
    result["wear_checks"] = store.rows(
        "SELECT code, zone, checked_on, thickness_mm, heats_at_check, inspector, note "
        "FROM lining_wear_checks WHERE campaign_id = ? ORDER BY checked_on, id",
        (row["id"],),
    )
    result["patches"] = store.rows(
        "SELECT code, patch_kind, patched_on, zone, material_kg, "
        "life_extension_heats, cost_cents, note FROM lining_patches "
        "WHERE campaign_id = ? ORDER BY patched_on, id",
        (row["id"],),
    )
    return result


def list_campaigns(store: Store, asset_code: str | None = None, status: str | None = None) -> Rows:
    wanted = (
        specs.check_member(status, specs.LINING_CAMPAIGN_STATUSES, "status") if status else None
    )
    rows = store.filtered(
        "SELECT * FROM lining_campaigns",
        [
            ("asset_code = ?", clean_code(asset_code, "asset code") if asset_code else None),
            ("status = ?", wanted),
        ],
        "installed_on DESC, id DESC",
    )
    return [_decorate(store, row) for row in rows]


def _require_active(store: Store, code: str) -> dict[str, Any]:
    row = _campaign_row(store, code)
    if row["status"] != "active":
        raise ConflictError(
            f"lining campaign {row['code']} is {row['status']}; only active campaigns change"
        )
    return row


def record_wear_check(
    store: Store,
    actor: str | None,
    code: str,
    campaign_code: str,
    zone: str,
    thickness_mm: int,
    *,
    checked_on: str | None = None,
    inspector: str = "",
    note: str = "",
) -> dict[str, Any]:
    """Measure one zone. A reading at or below the campaign minimum is
    recorded and flagged, not refused: the evidence matters most then."""
    campaign = _require_active(store, campaign_code)
    wear_zone = specs.check_member(zone, specs.WEAR_ZONES, "wear zone")
    if thickness_mm < 0:
        raise ValidationError("thickness cannot be negative")
    if thickness_mm > int(campaign["initial_thickness_mm"]):
        raise ValidationError(
            f"thickness {thickness_mm} mm exceeds the installed "
            f"{campaign['initial_thickness_mm']} mm"
        )
    day = parse_date(checked_on, "checked on") if checked_on else None
    heats_now = _asset_heats(store, campaign["asset_kind"], campaign["asset_code"])
    store.insert_audited(
        actor,
        "lining_wear_check",
        clean_code(code, "wear check code"),
        f"{campaign['code']} {wear_zone} {thickness_mm} mm",
        "lining_wear_checks",
        {
            "code": clean_code(code, "wear check code"),
            "campaign_id": campaign["id"],
            "zone": wear_zone,
            "checked_on": day.isoformat() if day else utc_now()[:10],
            "thickness_mm": thickness_mm,
            "heats_at_check": heats_now,
            "inspector": inspector.strip(),
            "note": note.strip(),
        },
        "wear check",
    )
    return {
        "code": clean_code(code, "wear check code"),
        "campaign_code": campaign["code"],
        "zone": wear_zone,
        "thickness_mm": thickness_mm,
        "min_thickness_mm": campaign["min_thickness_mm"],
        "below_minimum": thickness_mm <= int(campaign["min_thickness_mm"]),
        "heats_at_check": heats_now,
    }


def record_patch(
    store: Store,
    actor: str | None,
    code: str,
    campaign_code: str,
    patch_kind: str,
    zone: str,
    *,
    patched_on: str | None = None,
    material_kg: int = 0,
    life_extension_heats: int = 0,
    cost_cents: int = 0,
    note: str = "",
) -> dict[str, Any]:
    """Patch a worn zone. The declared life extension is the crew's
    estimate and feeds the effective rating; it is never inferred."""
    campaign = _require_active(store, campaign_code)
    kind = specs.check_member(patch_kind, specs.PATCH_KINDS, "patch kind")
    wear_zone = specs.check_member(zone, specs.WEAR_ZONES, "wear zone")
    for value, label in (
        (material_kg, "material kg"),
        (life_extension_heats, "life extension heats"),
        (cost_cents, "patch cost"),
    ):
        if value < 0:
            raise ValidationError(f"{label} cannot be negative")
    day = parse_date(patched_on, "patched on") if patched_on else None
    store.insert_audited(
        actor,
        "lining_patch",
        clean_code(code, "patch code"),
        f"{campaign['code']} {kind} {wear_zone} +{life_extension_heats} heats",
        "lining_patches",
        {
            "code": clean_code(code, "patch code"),
            "campaign_id": campaign["id"],
            "patch_kind": kind,
            "patched_on": day.isoformat() if day else utc_now()[:10],
            "zone": wear_zone,
            "material_kg": material_kg,
            "life_extension_heats": life_extension_heats,
            "cost_cents": cost_cents,
            "note": note.strip(),
        },
        "lining patch",
    )
    return get_campaign(store, campaign["code"])


def end_campaign(
    store: Store,
    actor: str | None,
    code: str,
    outcome: str,
    *,
    ended_on: str | None = None,
    reason: str = "",
) -> dict[str, Any]:
    """Close a campaign as relined, failed, or withdrawn. Failure and
    withdrawal need a stated end reason; a scheduled reline may omit it."""
    campaign = _require_active(store, code)
    status = specs.check_member(outcome, ("relined", "failed", "withdrawn"), "campaign outcome")
    end_reason = reason.strip()
    if end_reason:
        end_reason = specs.check_member(end_reason, specs.LINING_END_REASONS, "end reason")
    elif status != "relined":
        raise ValidationError(f"a {status} campaign needs an end reason")
    day = parse_date(ended_on, "ended on") if ended_on else None
    with store.audited(actor, "end_campaign", "lining_campaign", campaign["code"]) as entry:
        store.conn.execute(
            "UPDATE lining_campaigns SET status = ?, end_reason = ?, ended_on = ? WHERE id = ?",
            (status, end_reason, day.isoformat() if day else utc_now()[:10], campaign["id"]),
        )
        entry.detail = f"{status} {end_reason or '-'}"
    return get_campaign(store, campaign["code"])


def wear_forecast(store: Store, code: str) -> dict[str, Any]:
    """Project heats to the minimum thickness per zone from the first
    and latest readings. Zones with one reading report their margin
    without a rate; no rate is invented from a single point."""
    campaign = _campaign_row(store, code)
    checks = store.rows(
        "SELECT zone, thickness_mm, heats_at_check FROM lining_wear_checks "
        "WHERE campaign_id = ? ORDER BY heats_at_check, id",
        (campaign["id"],),
    )
    by_zone: dict[str, list[dict[str, Any]]] = {}
    for check in checks:
        by_zone.setdefault(check["zone"], []).append(check)
    zones: Rows = []
    minimum = int(campaign["min_thickness_mm"])
    for zone in sorted(by_zone):
        readings = by_zone[zone]
        latest = readings[-1]
        entry: dict[str, Any] = {
            "zone": zone,
            "readings": len(readings),
            "latest_thickness_mm": latest["thickness_mm"],
            "margin_mm": int(latest["thickness_mm"]) - minimum,
            "wear_mm_per_100_heats": None,
            "heats_to_minimum": None,
        }
        first = readings[0]
        heat_span = int(latest["heats_at_check"]) - int(first["heats_at_check"])
        worn = int(first["thickness_mm"]) - int(latest["thickness_mm"])
        if heat_span > 0 and worn > 0:
            entry["wear_mm_per_100_heats"] = worn * 100 // heat_span
            margin = int(latest["thickness_mm"]) - minimum
            entry["heats_to_minimum"] = 0 if margin <= 0 else margin * heat_span // worn
        zones.append(entry)
    decorated = _decorate(store, campaign)
    return {
        "campaign_code": campaign["code"],
        "asset_kind": campaign["asset_kind"],
        "asset_code": campaign["asset_code"],
        "status": campaign["status"],
        "heats_served": decorated["heats_served"],
        "heats_remaining_rated": decorated["heats_remaining"],
        "zones": zones,
        "limiting_zone": min(
            (z for z in zones if z["heats_to_minimum"] is not None),
            key=lambda z: z["heats_to_minimum"],
            default=None,
        ),
    }


def lining_report(store: Store, *, warn_bp: int = 8_000) -> dict[str, Any]:
    """Every active campaign with life used, zones below minimum, and
    lining cost per heat served across closed campaigns."""
    if not 0 < warn_bp <= 10_000:
        raise ValidationError("warn threshold must be within 1..10000 bp")
    active = [
        _decorate(store, row)
        for row in store.rows(
            "SELECT * FROM lining_campaigns WHERE status = 'active' ORDER BY asset_code"
        )
    ]
    below = store.rows(
        "SELECT c.code AS campaign_code, w.zone, w.thickness_mm, "
        "c.min_thickness_mm FROM lining_wear_checks w "
        "JOIN lining_campaigns c ON c.id = w.campaign_id "
        "WHERE c.status = 'active' AND w.thickness_mm <= c.min_thickness_mm "
        "AND w.id = (SELECT MAX(w2.id) FROM lining_wear_checks w2 "
        "WHERE w2.campaign_id = w.campaign_id AND w2.zone = w.zone) "
        "ORDER BY c.code, w.zone"
    )
    closed = store.rows(
        "SELECT * FROM lining_campaigns WHERE status != 'active' ORDER BY ended_on, id"
    )
    closed_rows: Rows = []
    for row in closed:
        decorated = _decorate(store, row)
        total_cost = int(row["install_cost_cents"]) + decorated["patch_cost_cents"]
        served = decorated["heats_served"]
        closed_rows.append(
            {
                "code": row["code"],
                "asset_code": row["asset_code"],
                "status": row["status"],
                "heats_served": served,
                "rated_heats": row["rated_heats"],
                "total_cost_cents": total_cost,
                "cost_per_heat_cents": total_cost // served if served else None,
            }
        )
    return {
        "active_campaigns": [
            {
                "code": row["code"],
                "asset_kind": row["asset_kind"],
                "asset_code": row["asset_code"],
                "material": row["material"],
                "heats_served": row["heats_served"],
                "effective_rated_heats": row["effective_rated_heats"],
                "life_used_bp": row["life_used_bp"],
                "heats_remaining": row["heats_remaining"],
            }
            for row in active
        ],
        "near_end_of_life": [row["code"] for row in active if row["life_used_bp"] >= warn_bp],
        "zones_below_minimum": below,
        "closed_campaigns": closed_rows,
    }
