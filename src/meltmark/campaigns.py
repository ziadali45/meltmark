"""Furnace campaigns and refractory: one lining's life from reline to
reline, the material it consumed, how its thickness wore, what it cost
per heat, and the criteria that say it should end.

Heats in a campaign are counted from the furnace lining counter
snapshotted at campaign start (and end), so the count reconciles with
the counter heats actually increment when they melt.
"""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, require_non_negative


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
