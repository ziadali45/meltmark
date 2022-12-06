"""Tooling life: usage counts, cost amortisation per casting, and
retirement. Castings credited to a tool are manual usage records plus
cavities of molds actually poured with it; amortisation spreads purchase
plus completed repairs over expected or actual castings, exact in
milli-cents.
"""

from typing import Any

from meltmark import molds, pattern_shop, specs, tooling
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, parse_date


def record_usage(
    store: Store,
    actor: str | None,
    code: str,
    tooling_code: str,
    castings: int,
    used_on: str,
    mold_code: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record castings made with a tool outside the mold flow (trial
    castings, work on another line). A tool in maintenance or retired
    cannot be used; the count feeds amortisation and life remaining."""
    code = clean_code(code, "usage code")
    if castings < 1:
        raise ValidationError(f"castings must be at least 1, got {castings}")
    used_day = parse_date(used_on, "used on")
    with store.audited(actor, "record_usage", "tooling", tooling_code) as entry:
        used_tool = tooling.get_tooling(store, tooling_code)
        entry.code = used_tool["code"]
        entry.detail = f"{castings} castings {code}"
        if used_tool["status"] != "available":
            raise ConflictError(
                f"tooling {used_tool['code']} is {used_tool['status']}; usage refused"
            )
        mold_id: int | None = None
        if mold_code:
            mold_id = molds.get_mold(store, mold_code)["id"]
        store.insert_unique(
            "INSERT INTO tooling_usage (code, tooling_id, mold_id, castings, "
            "used_on, actor, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                used_tool["id"],
                mold_id,
                castings,
                used_day.isoformat(),
                entry.actor,
                notes.strip(),
                utc_now(),
            ),
            "tooling usage",
            code,
        )
    return usage_summary(store, tooling_code)


def usage_summary(store: Store, tooling_code: str) -> dict[str, Any]:
    """Castings credited to a tool: manual usage records plus cavities of
    molds actually poured with it as pattern, in one aggregate query.
    Prepared-but-unpoured molds have not worn the pattern yet."""
    counted_tool = tooling.get_tooling(store, tooling_code)
    totals = store.aggregate(
        "SELECT "
        "(SELECT COALESCE(SUM(castings), 0) FROM tooling_usage "
        "WHERE tooling_id = ?) AS recorded_castings, "
        "(SELECT COUNT(*) FROM tooling_usage WHERE tooling_id = ?) AS usage_records, "
        "(SELECT COALESCE(SUM(cavities), 0) FROM molds WHERE pattern_id = ? "
        "AND status IN ('poured', 'shakeout', 'closed')) AS mold_castings, "
        "(SELECT COUNT(*) FROM molds WHERE pattern_id = ?) AS molds_made",
        (counted_tool["id"], counted_tool["id"], counted_tool["id"], counted_tool["id"]),
    )
    totals["tooling_code"] = counted_tool["code"]
    totals["total_castings"] = totals["recorded_castings"] + totals["mold_castings"]
    return totals


def amortisation(store: Store, tooling_code: str) -> dict[str, Any]:
    """Cost each casting must carry: purchase plus completed repairs,
    spread over expected life when declared, else over castings made so
    far. Milli-cents keep the division exact with its remainder."""
    profiled = pattern_shop.tool_profile(store, tooling_code)
    profile = profiled["profile"] or {}
    purchase = int(profile.get("purchase_cost_cents", 0))
    repairs = int(pattern_shop.repair_cost_total(store, tooling_code)["repair_cost_cents"])
    usage = usage_summary(store, tooling_code)
    expected = profile.get("expected_castings")
    basis = int(expected) if expected else int(usage["total_castings"])
    total_cost = purchase + repairs
    per_casting_mc = total_cost * 1000 // basis if basis else 0
    result: dict[str, Any] = {
        "tooling_code": profiled["code"],
        "purchase_cost_cents": purchase,
        "repair_cost_cents": repairs,
        "total_cost_cents": total_cost,
        "expected_castings": expected,
        "castings_made": usage["total_castings"],
        "basis_castings": basis,
        "cost_per_casting_milli_cents": per_casting_mc,
        "cost_per_casting_remainder": (total_cost * 1000 % basis) if basis else 0,
    }
    if expected:
        result["life_used_bp"] = int(usage["total_castings"]) * 10_000 // int(expected)
        result["life_remaining_castings"] = int(expected) - int(usage["total_castings"])
    return result


def retire_tooling(
    store: Store, actor: str | None, tooling_code: str, reason: str, notes: str = ""
) -> dict[str, Any]:
    """Retire a tool with a stated reason. An open repair must be finished
    or cancelled first, so no job is left dangling on a retired tool."""
    reason = specs.check_member(reason, specs.TOOLING_RETIREMENT_REASONS, "retirement reason")
    with store.audited(actor, "retire", "tooling", tooling_code) as entry:
        retiring = tooling.get_tooling(store, tooling_code)
        entry.code = retiring["code"]
        entry.detail = f"reason={reason}" + (f" {notes.strip()}" if notes.strip() else "")
        if retiring["status"] == "retired":
            raise ConflictError(f"tooling {retiring['code']} is already retired")
        open_job = store.one(
            "SELECT code FROM tooling_repairs WHERE tooling_id = ? AND status = 'open'",
            (retiring["id"],),
        )
        if open_job is not None:
            raise ConflictError(
                f"tooling {retiring['code']} has open repair {open_job['code']}; "
                "finish or cancel it before retiring"
            )
        store.conn.execute("UPDATE tooling SET status = 'retired' WHERE id = ?", (retiring["id"],))
    result = pattern_shop.tool_profile(store, tooling_code)
    result["retirement_reason"] = reason
    return result
