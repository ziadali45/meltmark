"""8D problem-solving commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import eight_d, eight_d_closure, specs
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, "eight-d", "8D problem solving", "eight_d_command")
    open_cmd = grp.add_parser("open", help="open an 8D report")
    open_cmd.add_argument("--code", required=True)
    open_cmd.add_argument("--title", required=True)
    open_cmd.add_argument("--customer", default="")
    open_cmd.add_argument("--part", default="")
    open_cmd.add_argument("--opened-on")
    open_cmd.add_argument("--due-on")
    grp.add_parser("show", help="show a report with disciplines").add_argument("code")
    assign = grp.add_parser("assign", help="assign a discipline owner")
    assign.add_argument("code")
    assign.add_argument("discipline", choices=specs.EIGHT_D_DISCIPLINES)
    assign.add_argument("--owner", required=True)
    assign.add_argument("--due-on")
    complete = grp.add_parser("complete", help="complete a discipline with evidence")
    complete.add_argument("code")
    complete.add_argument("discipline", choices=specs.EIGHT_D_DISCIPLINES)
    complete.add_argument("--evidence", required=True)
    complete.add_argument("--completed-on")
    close = grp.add_parser("close", help="close when every discipline is complete")
    close.add_argument("code")
    close.add_argument("--closed-on")
    report = grp.add_parser("report", help="open reports, ageing, overdue disciplines")
    report.add_argument("--as-of")
    return {"eight-d": _eight_d}


def _eight_d(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.eight_d_command
    if command == "open":
        return ok(
            eight_d.open_report(
                store,
                config.actor,
                args.code,
                args.title,
                customer_code=args.customer,
                part_number=args.part,
                opened_on=args.opened_on,
                due_on=args.due_on,
            )
        )
    if command == "show":
        return ok(eight_d.get_report(store, args.code))
    if command == "assign":
        return ok(
            eight_d.assign_discipline(
                store, config.actor, args.code, args.discipline, args.owner, args.due_on
            )
        )
    if command == "complete":
        return ok(
            eight_d.complete_discipline(
                store,
                config.actor,
                args.code,
                args.discipline,
                args.evidence,
                args.completed_on,
            )
        )
    if command == "close":
        return ok(eight_d_closure.close_report(store, config.actor, args.code, args.closed_on))
    result = eight_d_closure.eight_d_report(store, args.as_of)
    return result, 1 if result["overdue_disciplines"] else 0
