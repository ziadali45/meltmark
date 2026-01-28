"""Ceramic foam filters: single-use filters seated in the
gating system to trap inclusions before metal reaches the
mould cavity. Pore density, material and the metal mass
passed decide whether a filter ran clean, loaded up,
choked the pour or cracked."""

from typing import Any

from meltmark import entities, specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def create_filter(
    store: Store,
    actor: str | None,
    code: str,
    material: str,
    pore_ppi: int,
    size_mm: int,
    batch: str = "",
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one ceramic filter into stock."""
    cleaned = clean_code(code, "filter code")
    checked = specs.check_member(material, specs.FILTER_MATERIALS, "filter material")
    store.insert_audited(
        actor,
        "ceramic_filter",
        cleaned,
        f"material={checked} ppi={pore_ppi} size_mm={size_mm}",
        "ceramic_filters",
        {
            "code": cleaned,
            "material": checked,
            "pore_ppi": require_positive(pore_ppi, "pore density"),
            "size_mm": require_positive(size_mm, "size"),
            "batch": batch.strip(),
            "cost_cents": cost_cents,
            "status": "in_stock",
            "notes": notes.strip(),
        },
        "ceramic filter",
    )
    return get_filter(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "filter_uses", "filter_id", "uses", "used_on, code")
    for row in rows:
        uses = row["uses"]
        row["uses_count"] = len(uses)
        row["metal_kg_total"] = sum(int(use["metal_kg"]) for use in uses)
        row["latest_verdict"] = uses[-1]["verdict"] if uses else None
        row["cost_per_tonne_milli_cents"] = (
            int(row["cost_cents"]) * 1_000_000 // row["metal_kg_total"]
            if row["metal_kg_total"]
            else None
        )
    return rows


get_filter = entities.code_getter("ceramic_filters", "ceramic filter", _decorate)
list_filters = entities.status_lister("ceramic_filters", specs.FILTER_STATUSES, _decorate, "code")


def set_filter_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a filter between stock, issued, used and scrap.
    A used filter cannot return to stock."""
    cleaned = clean_code(code, "filter code")
    checked = specs.check_member(status, specs.FILTER_STATUSES, "filter status")
    with store.audited(actor, "filter_status", "ceramic_filter", cleaned) as entry:
        row = store.by_code(
            "SELECT * FROM ceramic_filters WHERE code = ?",
            cleaned,
            "ceramic filter",
            "filter code",
        )
        entry.code = row["code"]
        if row["status"] in ("used", "scrapped") and checked in ("in_stock", "issued"):
            raise ValidationError(
                f"filter {row['code']} is {row['status']} and cannot return to stock"
            )
        entry.detail = f"{row['status']}->{checked}"
        store.conn.execute(
            "UPDATE ceramic_filters SET status = ? WHERE id = ?", (checked, row["id"])
        )
    return get_filter(store, cleaned)


def record_use(
    store: Store,
    actor: str | None,
    code: str,
    filter_code: str,
    heat_code: str,
    metal_kg: int,
    verdict: str,
    used_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record a filter's single pour and mark it used."""
    cleaned = clean_code(code, "filter use code")
    checked = specs.check_member(verdict, specs.FILTER_VERDICTS, "filter verdict")
    ceramic = get_filter(store, filter_code)
    if ceramic["status"] in ("used", "scrapped"):
        raise ValidationError(f"filter {ceramic['code']} is {ceramic['status']}")
    store.insert_audited(
        actor,
        "filter_use",
        cleaned,
        f"filter={ceramic['code']} heat={heat_code.strip()} verdict={checked}",
        "filter_uses",
        {
            "code": cleaned,
            "filter_id": ceramic["id"],
            "heat_code": clean_text(heat_code, "heat code"),
            "metal_kg": require_positive(metal_kg, "metal mass"),
            "verdict": checked,
            "used_on": date_or_today(used_on, "used date"),
            "notes": notes.strip(),
        },
        "filter use",
    )
    with store.audited(actor, "filter_status", "ceramic_filter", str(ceramic["code"])) as entry:
        entry.detail = f"{ceramic['status']}->used"
        store.conn.execute(
            "UPDATE ceramic_filters SET status = 'used' WHERE id = ?", (ceramic["id"],)
        )
    return get_filter(store, str(ceramic["code"]))


def report(store: Store) -> dict[str, Any]:
    """Filter stock and performance: census by status and
    material, verdict mix, metal filtered and problem
    batches with choked or cracked filters."""
    filters = list_filters(store)
    by_status = {
        status: sum(1 for item in filters if item["status"] == status)
        for status in specs.FILTER_STATUSES
    }
    by_material: dict[str, dict[str, Any]] = {}
    for material in specs.FILTER_MATERIALS:
        group = [item for item in filters if item["material"] == material]
        used = [item for item in group if item["uses_count"]]
        problem = sum(1 for item in used if item["latest_verdict"] in ("choked", "cracked"))
        by_material[material] = {
            "filters": len(group),
            "in_stock": sum(1 for item in group if item["status"] == "in_stock"),
            "used": len(used),
            "problem_bp": problem * 10_000 // len(used) if used else None,
        }
    verdicts = {
        verdict: sum(1 for item in filters if item["latest_verdict"] == verdict)
        for verdict in specs.FILTER_VERDICTS
    }
    problem_batches = sorted(
        {
            str(item["batch"])
            for item in filters
            if item["batch"] and item["latest_verdict"] in ("choked", "cracked")
        }
    )
    return {
        "filters": len(filters),
        "by_status": by_status,
        "by_material": by_material,
        "verdicts": verdicts,
        "metal_kg_total": sum(int(item["metal_kg_total"]) for item in filters),
        "stock_value_cents": sum(
            int(item["cost_cents"]) for item in filters if item["status"] == "in_stock"
        ),
        "problem_batches": problem_batches,
    }
