"""Furnace campaigns and refractory: one lining's life from reline to
reline, the material it consumed, how its thickness wore, what it cost
per heat, and the criteria that say it should end.

Heats in a campaign are counted from the furnace lining counter
snapshotted at campaign start (and end), so the count reconciles with
the counter heats actually increment when they melt.
"""

from typing import Any

from meltmark import furnaces, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date, require_non_negative


def create_refractory(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    cost_cents_per_kg: int = 0,
) -> dict[str, Any]:
    code = clean_code(code, "refractory code")
    name = clean_text(name, "refractory name")
    kind = specs.check_member(kind, specs.REFRACTORY_KINDS, "refractory kind")
    require_non_negative(cost_cents_per_kg, "cost per kg")
    with store.audited(actor, "create", "refractory_material", code) as entry:
        entry.detail = f"kind={kind}"
        store.insert_unique(
            "INSERT INTO refractory_materials (code, name, kind, "
            "cost_cents_per_kg, created_at) VALUES (?, ?, ?, ?, ?)",
            (code, name, kind, cost_cents_per_kg, utc_now()),
            "refractory material",
            code,
        )
    return get_refractory(store, code)


def get_refractory(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "refractory code")
    return store.one_or_raise(
        "SELECT r.*, COALESCE(SUM(c.mass_g), 0) AS consumed_g, "
        "COALESCE(SUM(c.cost_cents), 0) AS consumed_cost_cents "
        "FROM refractory_materials r "
        "LEFT JOIN refractory_consumption c ON c.material_id = r.id "
        "WHERE r.code = ? GROUP BY r.id",
        (cleaned,),
        "refractory material",
        cleaned,
    )


def list_refractory(store: Store, status: str | None = None) -> list[dict[str, Any]]:
    wanted = (
        specs.check_member(status, specs.REFRACTORY_STATUSES, "refractory status")
        if status
        else None
    )
    return store.rows(
        "SELECT * FROM refractory_materials WHERE (? IS NULL OR status = ?) ORDER BY code",
        (wanted, wanted),
    )


def retire_refractory(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.audited(actor, "retire", "refractory_material", code) as entry:
        material = get_refractory(store, code)
        entry.code = material["code"]
        if material["status"] == "retired":
            raise ConflictError(f"refractory {material['code']} is already retired")
        store.conn.execute(
            "UPDATE refractory_materials SET status = 'retired' WHERE id = ?",
            (material["id"],),
        )
    return get_refractory(store, code)


def refractory_by_kind(store: Store) -> list[dict[str, Any]]:
    """Refractory consumption grouped by material kind, aggregated in
    SQL so campaign cost reviews need no per-row arithmetic."""
    return store.rows(
        "SELECT mat.kind AS material_kind, COUNT(DISTINCT mat.id) AS materials, "
        "COALESCE(SUM(use_row.mass_g), 0) AS consumed_g, "
        "COALESCE(SUM(use_row.cost_cents), 0) AS consumed_cost_cents "
        "FROM refractory_materials mat "
        "LEFT JOIN refractory_consumption use_row ON use_row.material_id = mat.id "
        "GROUP BY mat.kind ORDER BY mat.kind"
    )


def start_campaign(
    store: Store,
    actor: str | None,
    code: str,
    furnace_code: str,
    started_on: str,
    heat_limit: int | None = None,
    min_thickness_tenth_mm: int | None = None,
    max_days: int | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Start a lining campaign on a furnace. One active campaign per
    furnace; the lining counter is snapshotted so heats in campaign
    reconcile with the counter heats increment."""
    code = clean_code(code, "campaign code")
    started_day = parse_date(started_on, "started on")
    for label, value in (
        ("heat limit", heat_limit),
        ("minimum thickness", min_thickness_tenth_mm),
        ("maximum days", max_days),
    ):
        if value is not None and value <= 0:
            raise ValidationError(f"{label} must be positive, got {value}")
    with store.audited(actor, "start_campaign", "furnace", furnace_code) as entry:
        furnace = furnaces.get_furnace(store, furnace_code)
        entry.code = furnace["code"]
        entry.detail = f"campaign {code}"
        if furnace["status"] == "retired":
            raise ConflictError(f"furnace {furnace['code']} is retired")
        active = store.one(
            "SELECT code FROM furnace_campaigns WHERE furnace_id = ? AND status = 'active'",
            (furnace["id"],),
        )
        if active is not None:
            raise ConflictError(
                f"furnace {furnace['code']} already has active campaign {active['code']}"
            )
        store.insert_unique(
            "INSERT INTO furnace_campaigns (code, furnace_id, started_on, "
            "start_lining_heats, heat_limit, min_thickness_tenth_mm, max_days, "
            "notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                furnace["id"],
                started_day.isoformat(),
                furnace["lining_heats"],
                heat_limit,
                min_thickness_tenth_mm,
                max_days,
                notes.strip(),
                utc_now(),
            ),
            "furnace campaign",
            code,
        )
    return get_campaign(store, code)


def _heats_and_cost(row: dict[str, Any]) -> dict[str, Any]:
    end_heats = row["end_lining_heats"]
    current = end_heats if end_heats is not None else row["furnace_lining_heats"]
    row["heats_in_campaign"] = int(current) - int(row["start_lining_heats"])
    heats_done = int(row["heats_in_campaign"])
    row["cost_per_heat_milli_cents"] = (
        int(row["refractory_cost_cents"]) * 1000 // heats_done if heats_done else 0
    )
    return row


def _decorate_campaign(store: Store, row: dict[str, Any]) -> dict[str, Any]:
    spend = store.aggregate(
        "SELECT COALESCE(SUM(mass_g), 0) AS refractory_g, "
        "COALESCE(SUM(cost_cents), 0) AS refractory_cost_cents, "
        "COUNT(*) AS consumption_records FROM refractory_consumption "
        "WHERE campaign_id = ?",
        (row["id"],),
    )
    row.update(spend)
    return _heats_and_cost(row)


def get_campaign(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "campaign code")
    row = store.one_or_raise(
        "SELECT c.*, f.code AS furnace_code, f.lining_heats AS furnace_lining_heats, "
        "f.status AS furnace_status FROM furnace_campaigns c "
        "JOIN furnaces f ON f.id = c.furnace_id WHERE c.code = ?",
        (cleaned,),
        "furnace campaign",
        cleaned,
    )
    return _decorate_campaign(store, row)


def list_campaigns(
    store: Store, furnace_code: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    furnace_filter = clean_code(furnace_code, "furnace code") if furnace_code else None
    status_filter = (
        specs.check_member(status, specs.CAMPAIGN_STATUSES, "campaign status") if status else None
    )
    rows = store.rows(
        "SELECT c.*, f.code AS furnace_code, f.lining_heats AS furnace_lining_heats, "
        "COALESCE(SUM(u.mass_g), 0) AS refractory_g, "
        "COALESCE(SUM(u.cost_cents), 0) AS refractory_cost_cents, "
        "COUNT(u.id) AS consumption_records "
        "FROM furnace_campaigns c JOIN furnaces f ON f.id = c.furnace_id "
        "LEFT JOIN refractory_consumption u ON u.campaign_id = c.id "
        "WHERE (? IS NULL OR f.code = ?) AND (? IS NULL OR c.status = ?) "
        "GROUP BY c.id ORDER BY c.started_on, c.code",
        (furnace_filter, furnace_filter, status_filter, status_filter),
    )
    return [_heats_and_cost(row) for row in rows]
