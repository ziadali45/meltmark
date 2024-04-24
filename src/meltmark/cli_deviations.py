"""Deviation request commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import deviations, deviations_report
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, "deviation", "deviation requests", "deviation_command")
    add = grp.add_parser("add", help="request a deviation")
    add.add_argument("--code", required=True)
    add.add_argument("--customer", required=True)
    add.add_argument("--part", required=True)
    add.add_argument("--description", required=True)
    add.add_argument("--quantity-limit", required=True, type=int)
    add.add_argument("--reason", default="")
    add.add_argument("--requested-on")
    grp.add_parser("show", help="show one deviation").add_argument("code")
    decide = grp.add_parser("decide", help="approve or reject a deviation")
    decide.add_argument("code")
    decide.add_argument("decision", choices=("approved", "rejected"))
    decide.add_argument("--by", required=True)
    decide.add_argument("--expires-on")
    decide.add_argument("--decided-on")
    use = grp.add_parser("use", help="consume approved deviation quantity")
    use.add_argument("code")
    use.add_argument("--quantity", required=True, type=int)
    use.add_argument("--on")
    report = grp.add_parser("report", help="ageing, expiring and expired deviations")
    report.add_argument("--as-of")
    return {"deviation": _deviation}


def _deviation(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.deviation_command
    if command == "add":
        return ok(
            deviations.create_deviation(
                store,
                config.actor,
                args.code,
                args.customer,
                args.part,
                args.description,
                args.quantity_limit,
                reason=args.reason,
                requested_on=args.requested_on,
            )
        )
    if command == "show":
        return ok(deviations.get_deviation(store, args.code))
    if command == "decide":
        return ok(
            deviations.decide_deviation(
                store,
                config.actor,
                args.code,
                args.decision,
                args.by,
                expires_on=args.expires_on,
                decided_on=args.decided_on,
            )
        )
    if command == "use":
        return ok(deviations.use_deviation(store, config.actor, args.code, args.quantity, args.on))
    result = deviations_report.deviation_report(store, args.as_of)
    flagged = bool(result["expired_still_approved"] or result["ageing_requests"])
    return result, 1 if flagged else 0
