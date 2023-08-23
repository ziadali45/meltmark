"""Energy management over the metered entries energy.py records: a
monthly budget per furnace or treatment unit, variance alerts at
ninety percent and over budget, intensity in milli-kWh per tonne of
charge by month and by asset, and a periodic review whose actions
are owned, dated and closed with evidence. Actuals always come from
recorded entries; a budget with no entries reports zero honestly
instead of disappearing."""

from typing import Any

from meltmark import assets, specs
from meltmark.errors import ConflictError
from meltmark.quality_costs import clean_period
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    parse_date,
    require_non_negative,
    require_positive,
)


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


def intensity_trend(store: Store, months: int = 6) -> dict[str, Any]:
    """Milli-kWh per tonne of charge by month. Charge is summed over
    distinct heats carrying entries that month, so several entries on
    one heat cannot multiply its charge mass."""
    require_positive(months, "trend months")
    periods = [
        row["period"]
        for row in store.rows(
            "SELECT DISTINCT substr(recorded_at, 1, 7) AS period FROM energy_entries "
            "WHERE source_kind = 'heat' ORDER BY period DESC LIMIT ?",
            (months,),
        )
    ]
    series = []
    for period in reversed(periods):
        energy = store.aggregate(
            "SELECT COALESCE(SUM(milli_kwh), 0) AS total, COUNT(DISTINCT heat_id) AS heats "
            "FROM energy_entries WHERE source_kind = 'heat' "
            "AND substr(recorded_at, 1, 7) = ?",
            (period,),
        )
        charge = store.aggregate(
            "WITH charged AS (SELECT DISTINCT heat_id FROM energy_entries "
            "WHERE source_kind = 'heat' AND substr(recorded_at, 1, 7) = ?) "
            "SELECT COALESCE(SUM(c.mass_g), 0) AS grams FROM charged "
            "JOIN charge_lines c ON c.heat_id = charged.heat_id",
            (period,),
        )
        grams = int(charge["grams"])
        series.append(
            {
                "period": period,
                "heats": int(energy["heats"]),
                "milli_kwh": int(energy["total"]),
                "charge_g": grams,
                "milli_kwh_per_tonne": int(energy["total"]) * 1_000_000 // grams if grams else None,
            }
        )
    return {"months": series}


def asset_intensity(store: Store, period: str) -> dict[str, Any]:
    """Per-asset intensity for one month against any target the
    month's budget carries."""
    month = clean_period(period)
    targets = {
        (b["asset_kind"], b["asset_code"]): b["target_milli_kwh_per_tonne"]
        for b in list_budgets(store, period=month)
    }
    rows = store.rows(
        "SELECT e.asset_kind, e.asset_code, SUM(e.milli_kwh) AS milli_kwh, "
        "COUNT(DISTINCT e.heat_id) AS heats FROM energy_entries e "
        "WHERE e.source_kind = 'heat' AND substr(e.recorded_at, 1, 7) = ? "
        "GROUP BY e.asset_kind, e.asset_code ORDER BY e.asset_code",
        (month,),
    )
    assets_out = []
    for row in rows:
        charge = store.aggregate(
            "WITH charged AS (SELECT DISTINCT heat_id FROM energy_entries "
            "WHERE source_kind = 'heat' AND asset_kind = ? AND asset_code = ? "
            "AND substr(recorded_at, 1, 7) = ?) "
            "SELECT COALESCE(SUM(c.mass_g), 0) AS grams FROM charged "
            "JOIN charge_lines c ON c.heat_id = charged.heat_id",
            (row["asset_kind"], row["asset_code"], month),
        )
        grams = int(charge["grams"])
        intensity = int(row["milli_kwh"]) * 1_000_000 // grams if grams else None
        target = targets.get((row["asset_kind"], row["asset_code"]))
        assets_out.append(
            {
                "asset_kind": row["asset_kind"],
                "asset_code": row["asset_code"],
                "heats": int(row["heats"]),
                "milli_kwh": int(row["milli_kwh"]),
                "charge_g": grams,
                "milli_kwh_per_tonne": intensity,
                "target_milli_kwh_per_tonne": target,
                "over_target": bool(
                    target is not None and intensity is not None and intensity > target
                ),
            }
        )
    return {"period": month, "assets": assets_out}


def open_review(
    store: Store,
    actor: str | None,
    code: str,
    period: str,
    reviewer: str,
    reviewed_on: str | None = None,
    summary: str = "",
) -> dict[str, Any]:
    month = clean_period(period)
    judge = clean_text(reviewer, "energy reviewer")
    day = parse_date(reviewed_on, "review date").isoformat() if reviewed_on else None
    store.insert_audited(
        actor, "energy_review", clean_code(code, "review code"),
        f"period={month} reviewer={judge}", "energy_reviews",
        {
            "code": clean_code(code, "review code"),
            "period": month,
            "reviewer": judge,
            "reviewed_on": day or utc_now()[:10],
            "summary": summary.strip(),
        },
        "energy review",
    )  # fmt: skip
    return get_review(store, code)


def get_review(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM energy_reviews WHERE code = ?", code, "energy review", "review code"
    )
    row["actions"] = store.rows(
        "SELECT * FROM energy_review_actions WHERE review_id = ? ORDER BY due_on, code",
        (row["id"],),
    )
    row["open_actions"] = sum(1 for a in row["actions"] if a["status"] == "open")
    return row


def add_action(
    store: Store,
    actor: str | None,
    code: str,
    review_code: str,
    title: str,
    owner: str = "",
    due_on: str | None = None,
    saving_milli_kwh: int | None = None,
) -> dict[str, Any]:
    if saving_milli_kwh is not None:
        require_non_negative(saving_milli_kwh, "expected saving")
    due = parse_date(due_on, "due date").isoformat() if due_on else None
    with store.audited(actor, "create", "energy_review_action", code) as entry:
        review = get_review(store, review_code)
        if review["status"] == "closed":
            raise ConflictError(f"energy review {review['code']} is closed")
        entry.detail = f"review={review['code']} owner={owner.strip() or '-'}"
        store.insert_unique(
            "INSERT INTO energy_review_actions (code, review_id, title, owner, due_on, "
            "saving_milli_kwh, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (clean_code(code, "action code"), review["id"], clean_text(title, "action title"),
             owner.strip(), due, saving_milli_kwh, entry.actor, utc_now()),
            "energy review action",
            code,
        )  # fmt: skip
    return get_action(store, code)


def get_action(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT a.*, r.code AS review_code FROM energy_review_actions a "
        "JOIN energy_reviews r ON r.id = a.review_id WHERE a.code = ?",
        code, "energy review action", "action code",
    )  # fmt: skip


def close_action(
    store: Store, actor: str | None, code: str, outcome: str, evidence: str
) -> dict[str, Any]:
    wanted = specs.check_member(outcome, ("done", "waived"), "action outcome")
    proof = clean_text(evidence, "action evidence")
    with store.audited(actor, "close", "energy_review_action", code) as entry:
        row = get_action(store, code)
        entry.code = row["code"]
        entry.detail = f"outcome={wanted} review={row['review_code']}"
        if row["status"] != "open":
            raise ConflictError(f"energy action {row['code']} is already {row['status']}")
        store.conn.execute(
            "UPDATE energy_review_actions SET status = ?, evidence = ? WHERE id = ?",
            (wanted, proof, row["id"]),
        )
    return get_action(store, code)


def close_review(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.audited(actor, "close", "energy_review", code) as entry:
        row = get_review(store, code)
        entry.code = row["code"]
        if row["status"] == "closed":
            raise ConflictError(f"energy review {row['code']} is already closed")
        if row["open_actions"]:
            raise ConflictError(
                f"energy review {row['code']} has {row['open_actions']} open actions"
            )
        store.conn.execute("UPDATE energy_reviews SET status = 'closed' WHERE id = ?", (row["id"],))
    return get_review(store, code)


def energy_report(store: Store, period: str, as_of: str | None = None) -> dict[str, Any]:
    month = clean_period(period)
    today = parse_date(as_of, "as of").isoformat() if as_of else utc_now()[:10]
    overdue = store.rows(
        "SELECT a.code, r.code AS review_code, a.title, a.owner, a.due_on "
        "FROM energy_review_actions a JOIN energy_reviews r ON r.id = a.review_id "
        "WHERE a.status = 'open' AND a.due_on IS NOT NULL AND a.due_on < ? "
        "ORDER BY a.due_on, a.code",
        (today,),
    )
    return {
        "period": month,
        "as_of": today,
        "variance": budget_variance(store, month),
        "intensity": asset_intensity(store, month),
        "overdue_actions": overdue,
        "open_reviews": [
            r["code"]
            for r in store.rows(
                "SELECT code FROM energy_reviews WHERE status = 'open' ORDER BY period, code"
            )
        ],
    }
