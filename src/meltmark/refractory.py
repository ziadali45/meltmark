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
