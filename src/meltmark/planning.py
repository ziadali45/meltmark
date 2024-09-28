"""Production planning for charge materials and cores. A charge
profile states, per part, the charge grams behind one good casting,
the melt yield and cores per casting, split across material kinds by
share. An MRP run explodes confirmed and in-production orders due
inside its horizon: required charge by material kind against
material-lot stock, required cores against core stock, shortages in
exact grams and units with a suggested order quantity. Orders whose
part has no profile are reported as unplanned, never silently
assumed."""

from datetime import timedelta
from typing import Any

from meltmark import core_inventory, specs, units
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    parse_date,
    require_positive,
    split_largest_remainder,
)


def set_profile(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    charge_g_per_casting: int,
    yield_bp: int = 10_000,
    cores_per_casting: int = 0,
) -> dict[str, Any]:
    part = clean_text(part_number, "part number")
    require_positive(charge_g_per_casting, "charge per casting")
    if not 1 <= yield_bp <= 10_000:
        raise ValidationError(f"yield must be 1..10000 bp, got {yield_bp}")
    units.require_non_negative(cores_per_casting, "cores per casting")
    cleaned = clean_code(code, "profile code")
    with store.audited(actor, "set_profile", "charge_profile", cleaned) as entry:
        entry.detail = f"part={part} charge_g={charge_g_per_casting} yield_bp={yield_bp}"
        existing = store.one("SELECT id FROM charge_profiles WHERE part_number = ?", (part,))
        if existing is not None:
            store.conn.execute(
                "UPDATE charge_profiles SET code = ?, charge_g_per_casting = ?, "
                "yield_bp = ?, cores_per_casting = ? WHERE id = ?",
                (cleaned, charge_g_per_casting, yield_bp, cores_per_casting, existing["id"]),
            )
        else:
            store.insert_audited_row(
                entry,
                "charge_profiles",
                {
                    "code": cleaned,
                    "part_number": part,
                    "charge_g_per_casting": charge_g_per_casting,
                    "yield_bp": yield_bp,
                    "cores_per_casting": cores_per_casting,
                },
                "charge profile",
                cleaned,
            )
    return get_profile(store, part)


def _decorate_profiles(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "charge_profile_lines", "profile_id", "lines", "material_kind")
    for row in rows:
        row["share_total_bp"] = sum(int(line["share_bp"]) for line in row["lines"])
    return rows


def get_profile(store: Store, part_number: str) -> dict[str, Any]:
    part = clean_text(part_number, "part number")
    row = store.one("SELECT * FROM charge_profiles WHERE part_number = ?", (part,))
    if row is None:
        raise ConflictError(f"no charge profile for part {part}")
    return _decorate_profiles(store, [row])[0]


def list_profiles(store: Store) -> Rows:
    rows = store.rows("SELECT * FROM charge_profiles ORDER BY part_number")
    return _decorate_profiles(store, rows)


def set_profile_line(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    material_kind: str,
    share_bp: int,
) -> dict[str, Any]:
    kind = specs.check_member(material_kind, specs.MATERIAL_KINDS, "material kind")
    if not 1 <= share_bp <= 10_000:
        raise ValidationError(f"share must be 1..10000 bp, got {share_bp}")
    cleaned = clean_code(code, "profile line code")
    with store.audited(actor, "set_profile_line", "charge_profile_line", cleaned) as entry:
        profile = get_profile(store, part_number)
        entry.detail = f"part={profile['part_number']} kind={kind} share_bp={share_bp}"
        others = sum(
            int(line["share_bp"]) for line in profile["lines"] if line["material_kind"] != kind
        )
        if others + share_bp > 10_000:
            raise ConflictError(
                f"profile shares for {profile['part_number']} would total "
                f"{others + share_bp} bp, over 10000"
            )
        existing = store.one(
            "SELECT id FROM charge_profile_lines WHERE profile_id = ? AND material_kind = ?",
            (profile["id"], kind),
        )
        if existing is not None:
            store.conn.execute(
                "UPDATE charge_profile_lines SET code = ?, share_bp = ? WHERE id = ?",
                (cleaned, share_bp, existing["id"]),
            )
        else:
            store.insert_audited_row(
                entry,
                "charge_profile_lines",
                {
                    "code": cleaned,
                    "profile_id": profile["id"],
                    "material_kind": kind,
                    "share_bp": share_bp,
                },
                "charge profile line",
                cleaned,
            )
    return get_profile(store, part_number)


def _decorate_runs(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "mrp_requirements", "run_id", "requirements", "kind, item_code")
    for row in rows:
        row["shortages"] = [r for r in row["requirements"] if int(r["shortage_qty"]) > 0]
    return rows


def get_run(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM mrp_runs WHERE code = ?", code, "mrp run", "mrp run code")
    return _decorate_runs(store, [row])[0]


def list_runs(store: Store, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM mrp_runs",
        [specs.member_filter("status = ?", status, specs.MRP_RUN_STATUSES, "status")],
        "run_on DESC, code",
    )
    return _decorate_runs(store, rows)


def set_run_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    wanted = specs.check_member(status, specs.MRP_RUN_STATUSES, "mrp run status")
    with store.audited(actor, "set_status", "mrp_run", code) as entry:
        row = get_run(store, code)
        entry.code = row["code"]
        entry.detail = f"status={wanted} shortages={len(row['shortages'])}"
        if row["status"] != "draft":
            raise ConflictError(f"mrp run {row['code']} is {row['status']}; only draft moves")
        if wanted == "draft":
            raise ConflictError(f"mrp run {row['code']} is already draft")
        store.conn.execute("UPDATE mrp_runs SET status = ? WHERE id = ?", (wanted, row["id"]))
    return get_run(store, code)


def shortage_report(store: Store, run_code: str | None = None) -> dict[str, Any]:
    """Shortages from one run, or the latest firmed run when none is
    named; no firmed run is an honest empty answer."""
    if run_code:
        run = get_run(store, run_code)
    else:
        latest = store.one(
            "SELECT code FROM mrp_runs WHERE status = 'firmed' "
            "ORDER BY run_on DESC, id DESC LIMIT 1"
        )
        if latest is None:
            return {"run_code": None, "shortages": [], "suggested_orders": []}
        run = get_run(store, latest["code"])
    return {
        "run_code": run["code"],
        "status": run["status"],
        "shortages": run["shortages"],
        "suggested_orders": [
            {
                "kind": r["kind"],
                "item_code": r["item_code"],
                "suggested_qty": int(r["suggested_qty"]),
                "need_by_on": r["need_by_on"],
            }
            for r in run["shortages"]
        ],
    }


def _open_orders(store: Store, horizon_end: str) -> Rows:
    return store.rows(
        "SELECT code, part_number, quantity, casting_weight_g, due_date, status "
        "FROM orders WHERE status IN ('confirmed', 'in_production') "
        "AND (due_date IS NULL OR due_date <= ?) ORDER BY due_date IS NULL, due_date, code",
        (horizon_end,),
    )


def run_mrp(
    store: Store,
    actor: str | None,
    code: str,
    horizon_days: int = 30,
    as_of: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Explode open orders due inside the horizon. Charge per casting
    is grossed up by melt yield, split across material kinds by
    profile share with largest-remainder so grams sum exactly, then
    netted against material-lot stock. Cores net against core stock.
    The run and its requirement lines land in one transaction."""
    require_positive(horizon_days, "planning horizon")
    start = parse_date(as_of, "as of") if as_of else parse_date(utc_now()[:10], "today")
    horizon_end = (start + timedelta(days=horizon_days)).isoformat()
    cleaned = clean_code(code, "mrp run code")
    with store.audited(actor, "run", "mrp_run", cleaned) as entry:
        run_id = store.insert_audited_row(
            entry,
            "mrp_runs",
            {
                "code": cleaned,
                "horizon_days": horizon_days,
                "run_on": start.isoformat(),
                "notes": notes.strip(),
            },
            "mrp run",
            cleaned,
        )
        charge_required: dict[str, int] = {}
        core_required: dict[str, int] = {}
        need_by: dict[tuple[str, str], str | None] = {}
        unplanned: list[str] = []
        for order in _open_orders(store, horizon_end):
            profile_row = store.one(
                "SELECT * FROM charge_profiles WHERE part_number = ?", (order["part_number"],)
            )
            if profile_row is None:
                unplanned.append(order["code"])
                continue
            profile = get_profile(store, order["part_number"])
            castings = int(order["quantity"])
            gross_g = (
                castings * int(profile["charge_g_per_casting"]) * 10_000 // int(profile["yield_bp"])
            )
            shares = [int(line["share_bp"]) for line in profile["lines"]]
            if shares and sum(shares) == 10_000:
                parts = split_largest_remainder(gross_g, shares)
                for line, grams in zip(profile["lines"], parts, strict=True):
                    kind = line["material_kind"]
                    charge_required[kind] = charge_required.get(kind, 0) + grams
                    key = ("charge_material", kind)
                    if order["due_date"] and (
                        need_by.get(key) is None or order["due_date"] < str(need_by[key])
                    ):
                        need_by[key] = order["due_date"]
            cores = castings * int(profile["cores_per_casting"])
            if cores:
                part = order["part_number"]
                core_required[part] = core_required.get(part, 0) + cores
                key = ("core", part)
                if order["due_date"] and (
                    need_by.get(key) is None or order["due_date"] < str(need_by[key])
                ):
                    need_by[key] = order["due_date"]
        entry.detail = (
            f"horizon_days={horizon_days} materials={len(charge_required)} "
            f"core_parts={len(core_required)} unplanned={len(unplanned)}"
        )
        sequence = 0
        for kind, required in sorted(charge_required.items()):
            sequence += 1
            on_hand = int(
                store.aggregate(
                    "SELECT COALESCE(SUM(remaining_g), 0) AS grams FROM material_lots "
                    "WHERE kind = ?",
                    (kind,),
                )["grams"]
            )
            shortage = max(required - on_hand, 0)
            reorder = int(
                store.aggregate(
                    "SELECT COALESCE(MAX(reorder_g), 0) AS grams FROM material_lots WHERE kind = ?",
                    (kind,),
                )["grams"]
            )
            suggested = shortage + reorder if shortage else 0
            store.insert_audited_row(
                entry,
                "mrp_requirements",
                {
                    "code": f"{cleaned}-M{sequence}",
                    "run_id": run_id,
                    "kind": "charge_material",
                    "item_code": kind,
                    "required_qty": required,
                    "on_hand_qty": on_hand,
                    "shortage_qty": shortage,
                    "suggested_qty": suggested,
                    "need_by_on": need_by.get(("charge_material", kind)),
                },
                "mrp requirement",
                f"{cleaned}-M{sequence}",
            )
        for part, required in sorted(core_required.items()):
            sequence += 1
            on_hand = int(core_inventory.inventory_for_part(store, part)["on_hand"])
            shortage = max(required - on_hand, 0)
            store.insert_audited_row(
                entry,
                "mrp_requirements",
                {
                    "code": f"{cleaned}-C{sequence}",
                    "run_id": run_id,
                    "kind": "core",
                    "item_code": part,
                    "required_qty": required,
                    "on_hand_qty": on_hand,
                    "shortage_qty": shortage,
                    "suggested_qty": shortage,
                    "need_by_on": need_by.get(("core", part)),
                },
                "mrp requirement",
                f"{cleaned}-C{sequence}",
            )
    result = get_run(store, cleaned)
    result["unplanned_orders"] = unplanned
    return result
