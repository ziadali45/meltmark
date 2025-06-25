"""Charge optimisation: cheapest blend of candidate materials that
hits a chemistry window at a stated total mass. Candidates state
cost, element content, availability and carbon intensity; the
solver prices exact two- and three-material blends on a window
edge and keeps the cheapest feasible one. Amounts are integer
kilograms; rounded blends outside the window are refused."""

from fractions import Fraction
from itertools import combinations
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text


def create_plan(
    store: Store,
    actor: str | None,
    code: str,
    alloy_code: str,
    element: str,
    total_kg: int,
    min_bp: int,
    max_bp: int,
    notes: str = "",
) -> dict[str, Any]:
    """Open a charge plan for one alloy, element and total mass."""
    cleaned = clean_code(code, "plan code")
    alloy = clean_text(alloy_code, "alloy code")
    symbol = clean_text(element, "element")
    if total_kg <= 0:
        raise ValidationError("total charge must be positive kilograms")
    if not 0 <= min_bp <= max_bp <= 10_000:
        raise ValidationError(f"chemistry window must be 0..10000 bp, got {min_bp}..{max_bp}")
    store.insert_audited(
        actor,
        "charge_plan",
        cleaned,
        f"alloy={alloy} element={symbol} total_kg={total_kg}",
        "charge_plans",
        {
            "code": cleaned,
            "alloy_code": alloy,
            "element": symbol,
            "total_kg": total_kg,
            "min_bp": min_bp,
            "max_bp": max_bp,
            "notes": notes.strip(),
        },
        "charge plan",
    )
    return get_plan(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "charge_candidates", "plan_id", "candidates", "code")
    store.attach_children(rows, "charge_blends", "plan_id", "blend", "candidate_code")
    for row in rows:
        row["blend_summary"] = blend_summary(row)
    return rows


def blend_summary(plan: dict[str, Any]) -> dict[str, Any] | None:
    """Cost, chemistry and carbon of the recorded blend, or None
    while the plan has not been optimised."""
    if not plan["blend"]:
        return None
    by_code = {c["code"]: c for c in plan["candidates"]}
    lines = [(int(line["kg"]), by_code[line["candidate_code"]]) for line in plan["blend"]]
    total_kg = sum(kg for kg, _ in lines)
    cost = sum(kg * int(c["cost_cents_per_kg"]) for kg, c in lines)
    element_bp = sum(kg * int(c["element_bp"]) for kg, c in lines) // total_kg
    carbon = sum(kg * int(c["carbon_milli_kg_per_kg"]) for kg, c in lines)
    return {
        "total_kg": total_kg,
        "cost_cents": cost,
        "cost_cents_per_kg": cost // total_kg,
        "element_bp": element_bp,
        "carbon_milli_kg": carbon,
    }


def get_plan(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM charge_plans WHERE code = ?", code, "charge plan", "plan code"
    )
    return _decorate(store, [row])[0]


def list_plans(store: Store, alloy_code: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM charge_plans",
        [
            ("alloy_code = ?", alloy_code.strip() if alloy_code else None),
            specs.member_filter("status = ?", status, specs.CHARGE_PLAN_STATUSES, "status"),
        ],
        "code",
    )
    return _decorate(store, rows)


def add_candidate(
    store: Store,
    actor: str | None,
    code: str,
    plan_code: str,
    material: str,
    cost_cents_per_kg: int,
    element_bp: int,
    available_kg: int,
    carbon_milli_kg_per_kg: int = 0,
) -> dict[str, Any]:
    """Offer one candidate material to a draft charge plan."""
    cleaned = clean_code(code, "candidate code")
    name = clean_text(material, "material")
    if cost_cents_per_kg < 0 or available_kg <= 0 or carbon_milli_kg_per_kg < 0:
        raise ValidationError("cost and carbon must not be negative; availability positive")
    if not 0 <= element_bp <= 10_000:
        raise ValidationError(f"element content must be 0..10000 bp, got {element_bp}")
    with store.audited(actor, "add_candidate", "charge_plan", plan_code) as entry:
        plan = get_plan(store, plan_code)
        entry.code = plan["code"]
        if plan["status"] != "draft":
            raise ConflictError(f"plan {plan['code']} is {plan['status']}; candidates closed")
        if any(c["material"] == name for c in plan["candidates"]):
            raise ConflictError(f"plan {plan['code']} already offers {name}")
        entry.detail = f"candidate={cleaned} material={name} cost={cost_cents_per_kg}"
        store.insert_audited_row(
            entry,
            "charge_candidates",
            {
                "code": cleaned,
                "plan_id": plan["id"],
                "material": name,
                "cost_cents_per_kg": cost_cents_per_kg,
                "element_bp": element_bp,
                "available_kg": available_kg,
                "carbon_milli_kg_per_kg": carbon_milli_kg_per_kg,
            },
            "charge candidate",
            cleaned,
        )
    return get_plan(store, plan_code)


def _feasible(plan: dict[str, Any], amounts: dict[str, int]) -> bool:
    """Exact integer feasibility: mass, availability, window."""
    by_code = {c["code"]: c for c in plan["candidates"]}
    if sum(amounts.values()) != int(plan["total_kg"]):
        return False
    for code, kg in amounts.items():
        if kg <= 0 or kg > int(by_code[code]["available_kg"]):
            return False
    weighted = sum(kg * int(by_code[code]["element_bp"]) for code, kg in amounts.items())
    total = int(plan["total_kg"])
    return int(plan["min_bp"]) * total <= weighted <= int(plan["max_bp"]) * total


def _blend_cost(plan: dict[str, Any], amounts: dict[str, int]) -> tuple[int, int]:
    by_code = {c["code"]: c for c in plan["candidates"]}
    cost = sum(kg * int(by_code[code]["cost_cents_per_kg"]) for code, kg in amounts.items())
    carbon = sum(kg * int(by_code[code]["carbon_milli_kg_per_kg"]) for code, kg in amounts.items())
    return cost, carbon


def _pair_amounts(
    plan: dict[str, Any], first: dict[str, Any], second: dict[str, Any], edge_bp: Fraction
) -> dict[str, int] | None:
    """Integer amounts for a two-material blend on one window edge,
    rounded to whole kilograms and re-checked exactly."""
    total = int(plan["total_kg"])
    a, b = int(first["element_bp"]), int(second["element_bp"])
    if a == b:
        return None
    exact = Fraction(total) * (edge_bp - b) / (a - b)
    for kg_first in {int(exact), int(exact) + 1}:
        amounts = {str(first["code"]): kg_first, str(second["code"]): total - kg_first}
        if 0 < kg_first <= int(first["available_kg"]) and 0 < total - kg_first <= int(
            second["available_kg"]
        ):
            return amounts
    return None


def best_blend(plan: dict[str, Any]) -> dict[str, int] | None:
    """Cheapest feasible blend, or None when no candidate mix can
    hit the window at the stated mass within availability."""
    candidates = list(plan["candidates"])
    total = int(plan["total_kg"])
    options: list[dict[str, int]] = []
    for cand in candidates:
        amounts = {str(cand["code"]): total}
        if _feasible(plan, amounts):
            options.append(amounts)
    edges = {Fraction(int(plan["min_bp"])), Fraction(int(plan["max_bp"]))}
    for first, second in combinations(candidates, 2):
        for edge in edges:
            pair = _pair_amounts(plan, first, second, edge)
            if pair and _feasible(plan, pair):
                options.append(pair)
    for pinned, first, second in combinations(candidates, 3):
        for fixed in (pinned, first, second):
            rest = [c for c in (pinned, first, second) if c is not fixed]
            fixed_kg = min(int(fixed["available_kg"]), total)
            sub_plan = dict(plan)
            sub_plan["total_kg"] = total - fixed_kg
            lo = int(plan["min_bp"]) * total - fixed_kg * int(fixed["element_bp"])
            hi = int(plan["max_bp"]) * total - fixed_kg * int(fixed["element_bp"])
            if sub_plan["total_kg"] <= 0:
                continue
            for edge_total in (lo, hi):
                edge = Fraction(edge_total, int(sub_plan["total_kg"]))
                pair = _pair_amounts(sub_plan, rest[0], rest[1], edge)
                if pair:
                    merged = dict(pair)
                    merged[str(fixed["code"])] = fixed_kg
                    if _feasible(plan, merged):
                        options.append(merged)
    if not options:
        return None
    return min(options, key=lambda amounts: _blend_cost(plan, amounts))


def optimise_plan(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Record the cheapest feasible blend and mark the plan
    optimised. Refuses when no blend can hit the window."""
    with store.audited(actor, "optimise_plan", "charge_plan", code) as entry:
        plan = get_plan(store, code)
        entry.code = plan["code"]
        if plan["status"] not in ("draft", "optimised"):
            raise ConflictError(f"plan {plan['code']} is {plan['status']}; cannot optimise")
        if len(plan["candidates"]) < 1:
            raise ConflictError(f"plan {plan['code']} has no candidates to blend")
        blend = best_blend(plan)
        if blend is None:
            raise ConflictError(
                f"no blend of {len(plan['candidates'])} candidates hits "
                f"{plan['min_bp']}..{plan['max_bp']} bp at {plan['total_kg']} kg"
            )
        store.conn.execute("DELETE FROM charge_blends WHERE plan_id = ?", (plan["id"],))
        for candidate_code in sorted(blend):
            store.insert_audited_row(
                entry,
                "charge_blends",
                {
                    "code": f"{plan['code']}:{candidate_code}",
                    "plan_id": plan["id"],
                    "candidate_code": candidate_code,
                    "kg": blend[candidate_code],
                },
                "charge blend",
                f"{plan['code']}:{candidate_code}",
            )
        store.conn.execute(
            "UPDATE charge_plans SET status = 'optimised' WHERE id = ?", (plan["id"],)
        )
        cost, carbon = _blend_cost(plan, blend)
        entry.detail = f"blend={blend} cost_cents={cost} carbon_milli_kg={carbon}"
    return get_plan(store, code)


def release_plan(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Release an optimised plan for the melt shop to charge."""
    with store.audited(actor, "release_plan", "charge_plan", code) as entry:
        plan = get_plan(store, code)
        entry.code = plan["code"]
        if plan["status"] != "optimised":
            raise ConflictError(f"plan {plan['code']} is {plan['status']}; optimise first")
        summary = plan["blend_summary"]
        if summary is None or summary["total_kg"] != int(plan["total_kg"]):
            raise ConflictError(f"plan {plan['code']} blend does not cover the total mass")
        store.conn.execute(
            "UPDATE charge_plans SET status = 'released' WHERE id = ?", (plan["id"],)
        )
        entry.detail = f"cost_cents={summary['cost_cents']} element_bp={summary['element_bp']}"
    return get_plan(store, code)


def cancel_plan(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Cancel a draft or optimised plan; released plans stand."""
    with store.audited(actor, "cancel_plan", "charge_plan", code) as entry:
        plan = get_plan(store, code)
        entry.code = plan["code"]
        if plan["status"] == "released":
            raise ConflictError(f"plan {plan['code']} is released; it cannot be cancelled")
        if plan["status"] == "cancelled":
            raise ConflictError(f"plan {plan['code']} is already cancelled")
        store.conn.execute(
            "UPDATE charge_plans SET status = 'cancelled' WHERE id = ?", (plan["id"],)
        )
        entry.detail = f"was={plan['status']}"
    return get_plan(store, code)


def charge_report(store: Store) -> Rows:
    """Per-alloy charge plan counts and released blend economics."""
    plans = list_plans(store)
    by_alloy: dict[str, dict[str, Any]] = {}
    for plan in plans:
        bucket = by_alloy.setdefault(
            str(plan["alloy_code"]),
            {
                "alloy_code": plan["alloy_code"],
                "plans": 0,
                "released": 0,
                "released_kg": 0,
                "released_cost_cents": 0,
                "released_carbon_milli_kg": 0,
            },
        )
        bucket["plans"] += 1
        if plan["status"] == "released" and plan["blend_summary"]:
            bucket["released"] += 1
            bucket["released_kg"] += plan["blend_summary"]["total_kg"]
            bucket["released_cost_cents"] += plan["blend_summary"]["cost_cents"]
            bucket["released_carbon_milli_kg"] += plan["blend_summary"]["carbon_milli_kg"]
    rows = [by_alloy[key] for key in sorted(by_alloy)]
    for row in rows:
        row["cost_cents_per_kg"] = (
            row["released_cost_cents"] // row["released_kg"] if row["released_kg"] else None
        )
    return rows
