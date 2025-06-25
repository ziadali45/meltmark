"""Inspection commands: plans, lot inspections and nonconformances.
Dimensional values are millimetres on the command line and integer
micrometres in storage; hardness is Brinell HB in both."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common as cc
from meltmark import (
    inspection_outcomes,
    inspection_plans,
    inspections,
    ncr_ageing,
    nonconformances,
    plan_coverage,
    specs,
)
from meltmark.cli_common import Action, Config, Handlers, Store, SubParsers, add_command
from meltmark.cli_common import group_subparsers as group_subparsers
from meltmark.cli_common import ok as ok
from meltmark.errors import ValidationError
from meltmark.units import parse_micrometres

_R = cc.REQUIRED


def register(
    sub: SubParsers,
) -> Handlers:
    plan = group_subparsers(sub, "plan", "inspection plans", "plan_command")
    add_command(
        plan, "add", "add an inspection plan for a part and alloy",
        ("--code", _R), ("--part", _R), ("--alloy", _R),
        ("--revision", {"type": int, "default": 1}),
        ("--sample-size", {"type": int, "default": 1}),
    )  # fmt: skip
    add_command(
        plan, "check-add", "add a check; dimensional limits in mm, hardness in HB",
        "code", ("--name", _R),
        ("--kind", {"required": True, "choices": specs.CHECK_KINDS}),
        "--min", "--max", "--nominal",
    )  # fmt: skip
    add_command(plan, "show", "show one plan with its checks", "code")
    add_command(
        plan, "list", "list inspection plans",
        ("--status", {"choices": specs.PLAN_STATUSES}), "--part",
    )  # fmt: skip
    add_command(
        plan, "set-status", "activate or retire a plan", "code",
        ("status", {"choices": specs.PLAN_STATUSES}),
    )  # fmt: skip
    add_command(plan, "coverage", "inspection plan coverage of live part numbers")
    insp = group_subparsers(sub, "inspection", "lot inspections", "inspection_command")
    add_command(
        insp, "open", "open an inspection of a lot against a plan",
        ("--code", _R), ("--lot", _R), ("--plan", _R),
    )  # fmt: skip
    add_command(
        insp, "record", "record one check result", "code",
        ("--check", _R), "--measured-mm",
        ("--measured-hb", {"type": int}),
        ("--verdict", {"choices": specs.RESULT_VERDICTS}), "--note",
    )  # fmt: skip
    add_command(
        insp, "decide", "accept or reject an inspection", "code",
        ("decision", {"choices": ("accepted", "rejected")}), "--reason",
    )  # fmt: skip
    add_command(insp, "show", "show one inspection with results", "code")
    add_command(
        insp, "list", "list inspections",
        ("--status", {"choices": specs.INSPECTION_STATUSES}), "--lot",
    )  # fmt: skip
    add_command(insp, "outcomes", "inspection acceptance by plan, worst first")
    ncr = group_subparsers(sub, "ncr", "nonconformance records", "ncr_command")
    add_command(
        ncr, "raise", "raise a nonconformance against a lot",
        ("--code", _R), ("--lot", _R),
        ("--reason", {"required": True, "choices": specs.REASON_CODES}),
        ("--severity", {"required": True, "choices": specs.NCR_SEVERITIES}),
        ("--description", _R), "--inspection",
    )  # fmt: skip
    add_command(ncr, "show", "show one nonconformance", "code")
    add_command(
        ncr, "list", "list nonconformances",
        ("--status", {"choices": specs.NCR_STATUSES}), "--lot",
    )  # fmt: skip
    add_command(
        ncr, "close", "close with a disposition", "code",
        ("--disposition", {"required": True, "choices": specs.NCR_DISPOSITIONS}),
        "--note",
    )  # fmt: skip
    add_command(ncr, "ageing", "open NCR ageing and closure performance", "--as-of")
    return {"plan": _plan, "inspection": _inspection, "ncr": _ncr}


def _limit(kind: str, text: str | None) -> int | None:
    if text is None:
        return None
    if kind == "dimensional":
        return parse_micrometres(text)
    if kind == "hardness":
        try:
            return int(text)
        except ValueError as exc:
            raise ValidationError(f"hardness limit must be whole HB: {text!r}") from exc
    raise ValidationError(f"{kind} checks take no numeric limits")


def _plan(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _PLAN[args.plan_command](store, config, args)


def _inspection(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _INSPECTION[args.inspection_command](store, config, args)


def _ncr(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _NCR[args.ncr_command](store, config, args)


def _record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    if a.measured_mm is not None and a.measured_hb is not None:
        raise ValidationError("give one measured value, in mm or HB, not both")
    measured = parse_micrometres(a.measured_mm) if a.measured_mm is not None else a.measured_hb
    return ok(
        inspections.record_result(
            s,
            c.actor,
            a.code,
            a.check,
            measured_value=measured,
            verdict=a.verdict,
            note=a.note,
        )
    )


_PLAN: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        inspection_plans.create_plan(
            s,
            c.actor,
            a.code,
            a.part,
            a.alloy,
            revision=a.revision,
            sample_size=a.sample_size,
        )
    ),
    "check-add": lambda s, c, a: ok(
        inspection_plans.add_check(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            min_value=_limit(a.kind, a.min),
            max_value=_limit(a.kind, a.max),
            nominal_value=_limit(a.kind, a.nominal),
        )
    ),
    "show": lambda s, c, a: ok(inspection_plans.get_plan(s, a.code)),
    "list": lambda s, c, a: ok({"plans": inspection_plans.list_plans(s, a.status, a.part)}),
    "set-status": lambda s, c, a: ok(
        inspection_plans.set_plan_status(s, c.actor, a.code, a.status)
    ),
    "coverage": lambda s, c, a: ok(plan_coverage.plan_coverage(s)),
}

_INSPECTION: dict[str, Action] = {
    "open": lambda s, c, a: ok(inspections.open_inspection(s, c.actor, a.code, a.lot, a.plan)),
    "record": _record,
    "decide": lambda s, c, a: ok(
        inspections.decide(s, c.actor, a.code, a.decision, reason=a.reason)
    ),
    "show": lambda s, c, a: ok(inspections.get_inspection(s, a.code)),
    "list": lambda s, c, a: ok(
        {"inspections": inspections.list_inspections(s, status=a.status, lot_code=a.lot)}
    ),
    "outcomes": lambda s, c, a: ok(inspection_outcomes.inspection_outcomes(s)),
}

_NCR: dict[str, Action] = {
    "raise": lambda s, c, a: ok(
        nonconformances.raise_ncr(
            s,
            c.actor,
            a.code,
            a.lot,
            a.reason,
            a.severity,
            a.description,
            inspection_code=a.inspection,
        )
    ),
    "show": lambda s, c, a: ok(nonconformances.get_ncr(s, a.code)),
    "list": lambda s, c, a: ok({"nonconformances": nonconformances.list_ncrs(s, a.status, a.lot)}),
    "close": lambda s, c, a: ok(
        nonconformances.close_ncr(s, c.actor, a.code, a.disposition, closure_note=a.note)
    ),
    "ageing": lambda s, c, a: ok(ncr_ageing.ncr_ageing(s, as_of=a.as_of)),
}
