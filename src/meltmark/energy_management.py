"""Energy management over the metered entries energy.py records: a
monthly budget per furnace or treatment unit, variance alerts at
ninety percent and over budget, intensity in milli-kWh per tonne of
charge by month and by asset, and a periodic review whose actions
are owned, dated and closed with evidence. Actuals always come from
recorded entries; a budget with no entries reports zero honestly
instead of disappearing."""

from typing import Any

from meltmark import assets, specs
from meltmark.quality_costs import clean_period
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, require_positive


def set_budget(
    store: Store,
    actor: str | None,
    code: str,
    asset_kind: str,
    asset_code: str,
    period: str,
    budget_milli_kwh: int,
    target_milli_kwh_per_tonne: int | None = None,
) -> dict[str, Any]:
    month = clean_period(period)
    require_positive(budget_milli_kwh, "energy budget")
    if target_milli_kwh_per_tonne is not None:
        require_positive(target_milli_kwh_per_tonne, "intensity target")
    cleaned = clean_code(code, "budget code")
    with store.audited(actor, "set_budget", "energy_budget", cleaned) as entry:
        asset = assets.get_asset(store, asset_kind, asset_code)
        entry.detail = (
            f"asset={asset['asset_kind']}:{asset['asset_code']} period={month} "
            f"budget_milli_kwh={budget_milli_kwh}"
        )
        existing = store.one(
            "SELECT id FROM energy_budgets WHERE asset_kind = ? AND asset_code = ? AND period = ?",
            (asset["asset_kind"], asset["asset_code"], month),
        )
        if existing is not None:
            store.conn.execute(
                "UPDATE energy_budgets SET code = ?, budget_milli_kwh = ?, "
                "target_milli_kwh_per_tonne = ? WHERE id = ?",
                (cleaned, budget_milli_kwh, target_milli_kwh_per_tonne, existing["id"]),
            )
        else:
            store.conn.execute(
                "INSERT INTO energy_budgets (code, asset_kind, asset_code, period, "
                "budget_milli_kwh, target_milli_kwh_per_tonne, actor, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (cleaned, asset["asset_kind"], asset["asset_code"], month,
                 budget_milli_kwh, target_milli_kwh_per_tonne, entry.actor, utc_now()),
            )  # fmt: skip
    return get_budget(store, cleaned)


def get_budget(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM energy_budgets WHERE code = ?", code, "energy budget", "budget code"
    )


def list_budgets(
    store: Store, period: str | None = None, asset_code: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM energy_budgets",
        [
            ("period = ?", clean_period(period) if period else None),
            ("asset_code = ?", clean_code(asset_code, "asset code") if asset_code else None),
        ],
        "period, asset_kind, asset_code",
    )


def _actual_milli_kwh(store: Store, asset_kind: str, asset_code: str, period: str) -> int:
    row = store.aggregate(
        "SELECT COALESCE(SUM(milli_kwh), 0) AS total FROM energy_entries "
        "WHERE asset_kind = ? AND asset_code = ? AND substr(recorded_at, 1, 7) = ?",
        (asset_kind, asset_code, period),
    )
    return int(row["total"])


def budget_variance(store: Store, period: str) -> dict[str, Any]:
    """Every budgeted asset for the month with actual consumption,
    utilisation in basis points and an alert state: over budget,
    warning from ninety percent, or within budget. Assets consuming
    without a budget are listed too, never hidden."""
    month = clean_period(period)
    lines: list[dict[str, Any]] = []
    budgeted: set[tuple[str, str]] = set()
    for budget in list_budgets(store, period=month):
        actual = _actual_milli_kwh(store, budget["asset_kind"], budget["asset_code"], month)
        budgeted.add((budget["asset_kind"], budget["asset_code"]))
        utilisation = actual * 10_000 // int(budget["budget_milli_kwh"])
        if actual > int(budget["budget_milli_kwh"]):
            alert = "over_budget"
        elif utilisation >= specs.ENERGY_BUDGET_WARN_BP:
            alert = "warning"
        else:
            alert = "within_budget"
        lines.append(
            {
                "budget_code": budget["code"],
                "asset_kind": budget["asset_kind"],
                "asset_code": budget["asset_code"],
                "budget_milli_kwh": int(budget["budget_milli_kwh"]),
                "actual_milli_kwh": actual,
                "variance_milli_kwh": actual - int(budget["budget_milli_kwh"]),
                "utilisation_bp": utilisation,
                "alert": alert,
                "target_milli_kwh_per_tonne": budget["target_milli_kwh_per_tonne"],
            }
        )
    unbudgeted = [
        {
            "asset_kind": row["asset_kind"],
            "asset_code": row["asset_code"],
            "actual_milli_kwh": int(row["total"]),
        }
        for row in store.rows(
            "SELECT asset_kind, asset_code, SUM(milli_kwh) AS total FROM energy_entries "
            "WHERE substr(recorded_at, 1, 7) = ? GROUP BY asset_kind, asset_code "
            "ORDER BY asset_kind, asset_code",
            (month,),
        )
        if (row["asset_kind"], row["asset_code"]) not in budgeted
    ]
    return {
        "period": month,
        "budgets": lines,
        "unbudgeted": unbudgeted,
        "alerts": [line["asset_code"] for line in lines if line["alert"] != "within_budget"],
    }
