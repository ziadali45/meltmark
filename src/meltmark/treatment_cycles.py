"""Treatment cycle execution: start, complete with a hardness result, or
cancel. A completed cycle yields certificate data tying lot, order, alloy,
profile, and hardness verdict together."""

from typing import Any

from meltmark import alloys, crew, treatment
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import parse_moment


def start_cycle(
    store: Store, actor: str | None, code: str, at: str | None = None
) -> dict[str, Any]:
    with store.mutation(actor) as who:
        cycle = treatment.get_cycle(store, code)
        if cycle["status"] != "planned":
            raise ConflictError(f"cycle {cycle['code']} is {cycle['status']}; cannot start")
        unit = treatment.get_unit(store, cycle["unit_code"])
        if unit["status"] != "available":
            raise ConflictError(f"treatment unit {unit['code']} is {unit['status']}")
        running = store.one(
            "SELECT code FROM treatment_cycles WHERE unit_id = ? AND status = 'running'",
            (unit["id"],),
        )
        if running is not None:
            raise ConflictError(f"unit {unit['code']} already has running cycle {running['code']}")
        stamp = at or utc_now()
        parse_moment(stamp, "actual start")
        store.conn.execute(
            "UPDATE treatment_cycles SET status = 'running', actual_start = ? WHERE id = ?",
            (stamp, cycle["id"]),
        )
        store.audit(who, "start", "treatment_cycle", cycle["code"], f"unit={unit['code']}")
    return treatment.get_cycle(store, code)


def complete_cycle(
    store: Store,
    actor: str | None,
    code: str,
    hardness_hb: int | None = None,
    at: str | None = None,
    employee_code: str | None = None,
) -> dict[str, Any]:
    """Complete a running cycle, optionally recording the measured Brinell
    hardness that the certificate will judge against the alloy spec. A
    named employee must hold heat-treatment certification level 2+."""
    if hardness_hb is not None and not (0 < hardness_hb <= 1000):
        raise ValidationError(f"hardness must be 1..1000 HB, got {hardness_hb}")
    with store.audited(actor, "complete", "treatment_cycle", code) as entry:
        cycle = treatment.get_cycle(store, code)
        if cycle["status"] != "running":
            raise ConflictError(f"cycle {cycle['code']} is {cycle['status']}; cannot complete")
        signer = (
            crew.require_skill(store, employee_code, "heat_treatment") if employee_code else None
        )
        stamp = at or utc_now()
        if parse_moment(stamp, "actual end") < parse_moment(cycle["actual_start"], "actual start"):
            raise ValidationError("cycle completion is before it started")
        store.conn.execute(
            "UPDATE treatment_cycles SET status = 'completed', actual_end = ?, "
            "hardness_hb = ? WHERE id = ?",
            (stamp, hardness_hb, cycle["id"]),
        )
        entry.code = cycle["code"]
        entry.detail = (
            f"hardness={hardness_hb} HB" if hardness_hb is not None else "no hardness recorded"
        )
        if signer is not None:
            entry.detail += f" signer={signer['code']}"
    return treatment.get_cycle(store, code)


def cancel_cycle(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.mutation(actor) as who:
        cycle = treatment.get_cycle(store, code)
        if cycle["status"] != "planned":
            raise ConflictError(f"cycle {cycle['code']} is {cycle['status']}; cannot cancel")
        store.conn.execute(
            "UPDATE treatment_cycles SET status = 'cancelled' WHERE id = ?", (cycle["id"],)
        )
        store.audit(who, "cancel", "treatment_cycle", cycle["code"])
    return treatment.get_cycle(store, code)


def certificate(store: Store, code: str) -> dict[str, Any]:
    """Certificate data for a completed cycle. Refuses for cycles that have
    not completed, so a certificate can never describe planned work."""
    cycle = treatment.get_cycle(store, code)
    if cycle["status"] != "completed":
        raise ConflictError(
            f"cycle {cycle['code']} is {cycle['status']}; certificates need a completed cycle"
        )
    verdict = (
        alloys.hardness_verdict(cycle, cycle["hardness_hb"])
        if cycle["hardness_hb"] is not None
        else None
    )
    actual_minutes = (
        int(
            (
                parse_moment(cycle["actual_end"], "actual end")
                - parse_moment(cycle["actual_start"], "actual start")
            ).total_seconds()
        )
        // 60
    )
    return {
        "cycle_code": cycle["code"],
        "kind": cycle["kind"],
        "lot_code": cycle["lot_code"],
        "order_code": cycle["order_code"],
        "alloy_code": cycle["alloy_code"],
        "unit_code": cycle["unit_code"],
        "peak_temp_c": cycle["peak_temp_c"],
        "soak_minutes": cycle["soak_minutes"],
        "load_g": cycle["load_g"],
        "actual_start": cycle["actual_start"],
        "actual_end": cycle["actual_end"],
        "actual_minutes": actual_minutes,
        "hardness_hb": cycle["hardness_hb"],
        "hardness_min_hb": cycle["hardness_min_hb"],
        "hardness_max_hb": cycle["hardness_max_hb"],
        "hardness_verdict": verdict,
    }
