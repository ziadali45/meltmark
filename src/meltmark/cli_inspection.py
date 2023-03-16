"""Inspection commands: plans, lot inspections and nonconformances.
Dimensional values are millimetres on the command line and integer
micrometres in storage; hardness is Brinell HB in both."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import inspection_plans, inspections, nonconformances, specs
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_micrometres


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    plan_sub = group_subparsers(sub, "plan", "inspection plans", "plan_command")
    padd = plan_sub.add_parser("add", help="add an inspection plan for a part and alloy")
    padd.add_argument("--code", required=True)
    padd.add_argument("--part", required=True)
    padd.add_argument("--alloy", required=True)
    padd.add_argument("--revision", type=int, default=1)
    padd.add_argument("--sample-size", type=int, default=1)
    check = plan_sub.add_parser(
        "check-add", help="add a check; dimensional limits in mm, hardness in HB"
    )
    check.add_argument("code")
    check.add_argument("--name", required=True)
    check.add_argument("--kind", required=True, choices=specs.CHECK_KINDS)
    check.add_argument("--min")
    check.add_argument("--max")
    check.add_argument("--nominal")
    plan_sub.add_parser("show", help="show one plan with its checks").add_argument("code")
    plist = plan_sub.add_parser("list", help="list inspection plans")
    plist.add_argument("--status", choices=specs.PLAN_STATUSES)
    plist.add_argument("--part")
    pstatus = plan_sub.add_parser("set-status", help="activate or retire a plan")
    pstatus.add_argument("code")
    pstatus.add_argument("status", choices=specs.PLAN_STATUSES)

    insp_sub = group_subparsers(sub, "inspection", "lot inspections", "inspection_command")
    iopen = insp_sub.add_parser("open", help="open an inspection of a lot against a plan")
    iopen.add_argument("--code", required=True)
    iopen.add_argument("--lot", required=True)
    iopen.add_argument("--plan", required=True)
    record = insp_sub.add_parser("record", help="record one check result")
    record.add_argument("code")
    record.add_argument("--check", required=True)
    record.add_argument("--measured-mm")
    record.add_argument("--measured-hb", type=int)
    record.add_argument("--verdict", choices=specs.RESULT_VERDICTS)
    record.add_argument("--note")
    decide = insp_sub.add_parser("decide", help="accept or reject an inspection")
    decide.add_argument("code")
    decide.add_argument("decision", choices=("accepted", "rejected"))
    decide.add_argument("--reason")
    insp_sub.add_parser("show", help="show one inspection with results").add_argument("code")
    ilist = insp_sub.add_parser("list", help="list inspections")
    ilist.add_argument("--status", choices=specs.INSPECTION_STATUSES)
    ilist.add_argument("--lot")

    ncr_sub = group_subparsers(sub, "ncr", "nonconformance records", "ncr_command")
    raise_ = ncr_sub.add_parser("raise", help="raise a nonconformance against a lot")
    raise_.add_argument("--code", required=True)
    raise_.add_argument("--lot", required=True)
    raise_.add_argument("--reason", required=True, choices=specs.REASON_CODES)
    raise_.add_argument("--severity", required=True, choices=specs.NCR_SEVERITIES)
    raise_.add_argument("--description", required=True)
    raise_.add_argument("--inspection")
    ncr_sub.add_parser("show", help="show one nonconformance").add_argument("code")
    nlist = ncr_sub.add_parser("list", help="list nonconformances")
    nlist.add_argument("--status", choices=specs.NCR_STATUSES)
    nlist.add_argument("--lot")
    close = ncr_sub.add_parser("close", help="close with a disposition")
    close.add_argument("code")
    close.add_argument("--disposition", required=True, choices=specs.NCR_DISPOSITIONS)
    close.add_argument("--note")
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
    if args.plan_command == "add":
        return ok(
            inspection_plans.create_plan(
                store,
                config.actor,
                args.code,
                args.part,
                args.alloy,
                revision=args.revision,
                sample_size=args.sample_size,
            )
        )
    if args.plan_command == "check-add":
        return ok(
            inspection_plans.add_check(
                store,
                config.actor,
                args.code,
                args.name,
                args.kind,
                min_value=_limit(args.kind, args.min),
                max_value=_limit(args.kind, args.max),
                nominal_value=_limit(args.kind, args.nominal),
            )
        )
    if args.plan_command == "show":
        return ok(inspection_plans.get_plan(store, args.code))
    if args.plan_command == "list":
        return ok({"plans": inspection_plans.list_plans(store, args.status, args.part)})
    return ok(inspection_plans.set_plan_status(store, config.actor, args.code, args.status))


def _inspection(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.inspection_command == "open":
        return ok(inspections.open_inspection(store, config.actor, args.code, args.lot, args.plan))
    if args.inspection_command == "record":
        if args.measured_mm is not None and args.measured_hb is not None:
            raise ValidationError("give one measured value, in mm or HB, not both")
        measured = (
            parse_micrometres(args.measured_mm)
            if args.measured_mm is not None
            else args.measured_hb
        )
        return ok(
            inspections.record_result(
                store,
                config.actor,
                args.code,
                args.check,
                measured_value=measured,
                verdict=args.verdict,
                note=args.note,
            )
        )
    if args.inspection_command == "decide":
        return ok(
            inspections.decide(store, config.actor, args.code, args.decision, reason=args.reason)
        )
    if args.inspection_command == "show":
        return ok(inspections.get_inspection(store, args.code))
    listed = inspections.list_inspections(store, status=args.status, lot_code=args.lot)
    return ok({"inspections": listed})


def _ncr(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.ncr_command == "raise":
        return ok(
            nonconformances.raise_ncr(
                store,
                config.actor,
                args.code,
                args.lot,
                args.reason,
                args.severity,
                args.description,
                inspection_code=args.inspection,
            )
        )
    if args.ncr_command == "show":
        return ok(nonconformances.get_ncr(store, args.code))
    if args.ncr_command == "list":
        return ok({"nonconformances": nonconformances.list_ncrs(store, args.status, args.lot)})
    return ok(
        nonconformances.close_ncr(
            store, config.actor, args.code, args.disposition, closure_note=args.note
        )
    )
