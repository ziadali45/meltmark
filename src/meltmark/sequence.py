"""Heat sequencing: order heats on one furnace for one day so alloy
changeovers, flush metal and due times are weighed together.

A plan is a list of steps, each a heat with its alloy family, charge
mass, melt minutes and the minute of day it is due. Between steps
the furnace pays the changeover rule for the family pair (same
family is free unless a rule says otherwise; an unstated pair pays
the default wash). Evaluation walks the order once, accumulating
start/finish minutes, changeover and flush totals, and tardiness
against each due minute. The score is one number in minutes:
makespan plus flush kilograms plus double tardiness, so a late
heat hurts more than a slow wash."""

from itertools import permutations
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today

_DEFAULT_CHANGEOVER_MINUTES = 45
_DEFAULT_FLUSH_KG = 120


def create_plan(
    store: Store,
    actor: str | None,
    code: str,
    furnace_code: str,
    planned_on: str | None = None,
    start_minute: int = 360,
    notes: str = "",
) -> dict[str, Any]:
    """Open a draft sequence plan for one furnace and day."""
    cleaned = clean_code(code, "plan code")
    furnace = clean_text(furnace_code, "furnace code")
    if not 0 <= start_minute < 1440:
        raise ValidationError(f"start minute must be 0..1439, got {start_minute}")
    day = date_or_today(planned_on, "planned on")
    store.insert_audited(
        actor,
        "sequence_plan",
        cleaned,
        f"furnace={furnace} planned_on={day}",
        "sequence_plans",
        {
            "code": cleaned,
            "furnace_code": furnace,
            "planned_on": day,
            "start_minute": start_minute,
            "notes": notes.strip(),
        },
        "sequence plan",
    )
    return get_plan(store, cleaned)


def _with_steps(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "sequence_steps", "plan_id", "steps", "position")
    rules = _rules(store)
    for row in rows:
        row["evaluation"] = evaluate_steps(row["steps"], int(row["start_minute"]), rules)
    return rows


def get_plan(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM sequence_plans WHERE code = ?", code, "sequence plan", "plan code"
    )
    return _with_steps(store, [row])[0]


def list_plans(store: Store, furnace_code: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM sequence_plans",
        [
            ("furnace_code = ?", furnace_code.strip() if furnace_code else None),
            specs.member_filter("status = ?", status, specs.SEQUENCE_STATUSES, "status"),
        ],
        "planned_on DESC, code",
    )
    return _with_steps(store, rows)


def _rules(store: Store) -> dict[tuple[str, str], tuple[int, int]]:
    return {
        (row["from_family"], row["to_family"]): (int(row["minutes"]), int(row["flush_kg"]))
        for row in store.rows(
            "SELECT from_family, to_family, minutes, flush_kg FROM changeover_rules"
        )
    }


def changeover_cost(
    rules: dict[tuple[str, str], tuple[int, int]], source: str, target: str
) -> tuple[int, int]:
    """Wash minutes and flush kilograms for a family switch. Same
    family is free unless a rule states otherwise; an unstated
    switch pays the default wash rather than assuming zero."""
    if (source, target) in rules:
        return rules[(source, target)]
    if source == target:
        return 0, 0
    return _DEFAULT_CHANGEOVER_MINUTES, _DEFAULT_FLUSH_KG


def evaluate_steps(
    steps: list[dict[str, Any]],
    start_minute: int,
    rules: dict[tuple[str, str], tuple[int, int]],
) -> dict[str, Any]:
    """Walk an ordered step list once, deriving start/finish minute,
    changeover and tardiness per step plus plan totals and score."""
    clock = start_minute
    previous: str | None = None
    changeover_minutes = flush_kg = tardiness = 0
    timed: list[dict[str, Any]] = []
    for step in steps:
        wash, flush = (
            (0, 0)
            if previous is None
            else changeover_cost(rules, previous, str(step["alloy_family"]))
        )
        start = clock + wash
        finish = start + int(step["melt_minutes"])
        late = max(0, finish - int(step["due_minute"]))
        timed.append(
            {
                "code": step["code"],
                "heat_code": step["heat_code"],
                "alloy_family": step["alloy_family"],
                "changeover_minutes": wash,
                "flush_kg": flush,
                "start_minute": start,
                "finish_minute": finish,
                "tardiness_minutes": late,
            }
        )
        changeover_minutes += wash
        flush_kg += flush
        tardiness += late
        clock = finish
        previous = str(step["alloy_family"])
    makespan = clock - start_minute if steps else 0
    return {
        "steps": timed,
        "makespan_minutes": makespan,
        "changeover_minutes": changeover_minutes,
        "flush_kg": flush_kg,
        "tardiness_minutes": tardiness,
        "late_steps": sum(1 for item in timed if item["tardiness_minutes"] > 0),
        "score": makespan + flush_kg + 2 * tardiness,
    }


def add_step(
    store: Store,
    actor: str | None,
    code: str,
    plan_code: str,
    heat_code: str,
    alloy_family: str,
    charge_kg: int,
    melt_minutes: int,
    due_minute: int,
) -> dict[str, Any]:
    """Append one heat to a draft plan at the next position. A heat
    appears once per plan; released plans take no new steps."""
    cleaned = clean_code(code, "step code")
    heat = clean_text(heat_code, "heat code")
    family = specs.check_member(alloy_family, specs.ALLOY_FAMILIES, "alloy family")
    if charge_kg <= 0 or melt_minutes <= 0:
        raise ValidationError("charge and melt minutes must be positive")
    if not 0 <= due_minute < 1440:
        raise ValidationError(f"due minute must be 0..1439, got {due_minute}")
    with store.audited(actor, "add_step", "sequence_plan", plan_code) as entry:
        plan = get_plan(store, plan_code)
        entry.code = plan["code"]
        if plan["status"] not in ("draft", "optimised"):
            raise ConflictError(f"plan {plan['code']} is {plan['status']}; steps are closed")
        if any(step["heat_code"] == heat for step in plan["steps"]):
            raise ConflictError(f"plan {plan['code']} already sequences {heat}")
        position = len(plan["steps"]) + 1
        entry.detail = f"step={cleaned} heat={heat} family={family} position={position}"
        store.insert_audited_row(
            entry,
            "sequence_steps",
            {
                "code": cleaned,
                "plan_id": plan["id"],
                "position": position,
                "heat_code": heat,
                "alloy_family": family,
                "charge_kg": charge_kg,
                "melt_minutes": melt_minutes,
                "due_minute": due_minute,
            },
            "sequence step",
            cleaned,
        )
    return get_plan(store, plan_code)


def set_changeover_rule(
    store: Store,
    actor: str | None,
    code: str,
    from_family: str,
    to_family: str,
    minutes: int,
    flush_kg: int = 0,
) -> dict[str, Any]:
    """State the wash cost of switching between two alloy families.
    Re-stating a pair replaces its rule; the audit keeps both."""
    cleaned = clean_code(code, "rule code")
    source = specs.check_member(from_family, specs.ALLOY_FAMILIES, "from family")
    target = specs.check_member(to_family, specs.ALLOY_FAMILIES, "to family")
    if minutes < 0 or flush_kg < 0:
        raise ValidationError("changeover minutes and flush must not be negative")
    with store.audited(actor, "set_rule", "changeover_rule", cleaned) as entry:
        entry.detail = f"{source}->{target} minutes={minutes} flush_kg={flush_kg}"
        store.conn.execute(
            "DELETE FROM changeover_rules WHERE from_family = ? AND to_family = ?",
            (source, target),
        )
        store.insert_audited_row(
            entry,
            "changeover_rules",
            {
                "code": cleaned,
                "from_family": source,
                "to_family": target,
                "minutes": minutes,
                "flush_kg": flush_kg,
            },
            "changeover rule",
            cleaned,
        )
    return {
        "code": cleaned,
        "from_family": source,
        "to_family": target,
        "minutes": minutes,
        "flush_kg": flush_kg,
    }


def _best_order(
    steps: list[dict[str, Any]],
    start_minute: int,
    rules: dict[tuple[str, str], tuple[int, int]],
) -> list[dict[str, Any]]:
    """Lowest-score order: exact over every permutation up to eight
    steps, then greedy nearest-changeover with due-minute ties."""
    if len(steps) <= 8:
        return list(
            min(
                permutations(steps),
                key=lambda order: evaluate_steps(list(order), start_minute, rules)["score"],
            )
        )
    remaining = list(steps)
    ordered: list[dict[str, Any]] = []
    previous: str | None = None
    while remaining:

        def key(step: dict[str, Any], prev: str | None = previous) -> tuple[int, int, str]:
            wash, flush = (
                (0, 0) if prev is None else changeover_cost(rules, prev, str(step["alloy_family"]))
            )
            return wash + flush, int(step["due_minute"]), str(step["code"])

        chosen = min(remaining, key=key)
        ordered.append(chosen)
        remaining.remove(chosen)
        previous = str(chosen["alloy_family"])
    return ordered


def optimise_plan(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Reorder a draft plan to its lowest-score sequence and mark it
    optimised, reporting the score before and after."""
    with store.audited(actor, "optimise", "sequence_plan", code) as entry:
        plan = get_plan(store, code)
        entry.code = plan["code"]
        if plan["status"] not in ("draft", "optimised"):
            raise ConflictError(f"plan {plan['code']} is {plan['status']}; cannot optimise")
        if len(plan["steps"]) < 2:
            raise ConflictError(f"plan {plan['code']} needs at least two steps to optimise")
        before = int(plan["evaluation"]["score"])
        ordered = _best_order(plan["steps"], int(plan["start_minute"]), _rules(store))
        for position, step in enumerate(ordered, start=1):
            store.conn.execute(
                "UPDATE sequence_steps SET position = ? WHERE id = ?",
                (-position, step["id"]),
            )
        for position, step in enumerate(ordered, start=1):
            store.conn.execute(
                "UPDATE sequence_steps SET position = ? WHERE id = ?", (position, step["id"])
            )
        store.conn.execute(
            "UPDATE sequence_plans SET status = 'optimised' WHERE id = ?", (plan["id"],)
        )
        entry.detail = f"score_before={before}"
    result = get_plan(store, code)
    result["score_before"] = before
    result["score_after"] = int(result["evaluation"]["score"])
    return result


def release_plan(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Release an optimised plan to the melt shop. A plan with a
    late step does not release; the sequence must be fixed first."""
    with store.audited(actor, "release", "sequence_plan", code) as entry:
        plan = get_plan(store, code)
        entry.code = plan["code"]
        if plan["status"] != "optimised":
            raise ConflictError(f"plan {plan['code']} is {plan['status']}; optimise first")
        if int(plan["evaluation"]["late_steps"]) > 0:
            raise ConflictError(
                f"plan {plan['code']} has {plan['evaluation']['late_steps']} late steps"
            )
        entry.detail = f"score={plan['evaluation']['score']}"
        store.conn.execute(
            "UPDATE sequence_plans SET status = 'released' WHERE id = ?", (plan["id"],)
        )
    return get_plan(store, code)


def sequence_report(store: Store) -> dict[str, Any]:
    """Plans by status and furnace with mean score and total flush,
    so changeover waste is visible per furnace."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS plans, SUM(status = 'released') AS released, "
        "SUM(status = 'optimised') AS optimised FROM sequence_plans"
    )
    plans = list_plans(store)
    by_furnace: dict[str, dict[str, Any]] = {}
    for plan in plans:
        bucket = by_furnace.setdefault(
            plan["furnace_code"],
            {
                "furnace_code": plan["furnace_code"],
                "plans": 0,
                "score_total": 0,
                "flush_kg": 0,
                "late_steps": 0,
            },
        )
        bucket["plans"] += 1
        bucket["score_total"] += int(plan["evaluation"]["score"])
        bucket["flush_kg"] += int(plan["evaluation"]["flush_kg"])
        bucket["late_steps"] += int(plan["evaluation"]["late_steps"])
    ranked = sorted(by_furnace.values(), key=lambda b: (-b["score_total"], b["furnace_code"]))
    for bucket in ranked:
        bucket["mean_score"] = bucket["score_total"] // bucket["plans"]
    return {
        "plans": int(totals["plans"]),
        "released": int(totals["released"] or 0),
        "optimised": int(totals["optimised"] or 0),
        "by_furnace": ranked,
    }
