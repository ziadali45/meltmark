"""Sampling severity switching per inspection plan.

Rules, applied on each recorded lot outcome:
- normal: two rejections among the last five outcomes tighten;
  ten consecutive acceptances reduce.
- tightened: five consecutive acceptances return to normal.
- reduced: one rejection returns to normal.
Every outcome is kept with the severity before and after, so the
current state can always be replayed and audited.
"""

from typing import Any

from meltmark import inspection_plans, specs
from meltmark.errors import ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, date_or_today


def _state(store: Store, plan_id: int) -> dict[str, Any]:
    row = store.one("SELECT * FROM inspection_switching WHERE plan_id = ?", (plan_id,))
    if row is None:
        return {
            "severity": "normal",
            "consecutive_accepts": 0,
            "recent_outcomes": "",
        }
    return row


def switching_state(store: Store, plan_code: str) -> dict[str, Any]:
    plan = inspection_plans.get_plan(store, plan_code)
    state = _state(store, int(plan["id"]))
    history = store.rows(
        "SELECT code, outcome, severity_before, severity_after, recorded_on "
        "FROM switching_outcomes WHERE plan_id = ? ORDER BY recorded_on, code",
        (plan["id"],),
    )
    return {
        "plan_code": plan["code"],
        "severity": state["severity"],
        "consecutive_accepts": state["consecutive_accepts"],
        "recent_outcomes": state["recent_outcomes"],
        "outcomes_recorded": len(history),
        "history": history,
    }


def _next_severity(severity: str, accepts: int, recent: str) -> str:
    if severity == "normal":
        if recent[-5:].count("R") >= 2:
            return "tightened"
        if accepts >= 10:
            return "reduced"
    elif (severity == "tightened" and accepts >= 5) or (
        severity == "reduced" and recent.endswith("R")
    ):
        return "normal"
    return severity


def record_outcome(
    store: Store,
    actor: str | None,
    code: str,
    plan_code: str,
    outcome: str,
    recorded_on: str | None = None,
) -> dict[str, Any]:
    """Record one lot outcome and apply the switching rules."""
    if outcome not in ("accepted", "rejected"):
        raise ValidationError("outcome must be accepted or rejected")
    code = clean_code(code, "outcome code")
    with store.audited(actor, "record", "switching_outcome", code) as entry:
        plan = inspection_plans.get_plan(store, plan_code)
        state = _state(store, int(plan["id"]))
        before = str(state["severity"])
        accepts = int(state["consecutive_accepts"]) + 1 if outcome == "accepted" else 0
        recent = (str(state["recent_outcomes"]) + ("A" if outcome == "accepted" else "R"))[-10:]
        after = _next_severity(before, accepts, recent)
        if after != before:
            accepts = 0
            recent = ""
        entry.detail = f"{plan['code']} {outcome} {before}->{after}"
        day = date_or_today(recorded_on, "recorded on")
        store.insert_unique(
            "INSERT INTO switching_outcomes (code, plan_id, outcome, "
            "severity_before, severity_after, recorded_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (code, plan["id"], outcome, before, after, day, entry.actor, utc_now()),
            "switching outcome",
            code,
        )
        store.conn.execute(
            "INSERT INTO inspection_switching (plan_id, severity, "
            "consecutive_accepts, recent_outcomes, updated_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(plan_id) DO UPDATE SET severity = excluded.severity, "
            "consecutive_accepts = excluded.consecutive_accepts, "
            "recent_outcomes = excluded.recent_outcomes, "
            "updated_on = excluded.updated_on, actor = excluded.actor",
            (plan["id"], after, accepts, recent, day, entry.actor, utc_now()),
        )
    return switching_state(store, plan_code)


def switching_report(store: Store) -> dict[str, Any]:
    """Severity across all plans; tightened plans are the signal."""
    rows = store.rows(
        "SELECT p.code AS plan_code, p.part_number, "
        "COALESCE(s.severity, 'normal') AS severity, "
        "COALESCE(s.consecutive_accepts, 0) AS consecutive_accepts "
        "FROM inspection_plans p "
        "LEFT JOIN inspection_switching s ON s.plan_id = p.id "
        "WHERE p.status = 'active' ORDER BY p.code"
    )
    counts = {severity: 0 for severity in specs.SWITCHING_SEVERITIES}
    for row in rows:
        counts[str(row["severity"])] += 1
    return {
        "plans": rows,
        "by_severity": counts,
        "tightened_plans": [row["plan_code"] for row in rows if row["severity"] == "tightened"],
    }
