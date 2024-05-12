"""Sample trial commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import trials
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, "trial", "sample casting trials", "trial_command")
    add = grp.add_parser("add", help="plan a sample trial")
    add.add_argument("--code", required=True)
    add.add_argument("--customer", required=True)
    add.add_argument("--part", required=True)
    add.add_argument("--quantity", required=True, type=int)
    add.add_argument("--alloy")
    add.add_argument("--planned-on")
    grp.add_parser("show", help="show one trial").add_argument("code")
    pour = grp.add_parser("pour", help="record trial pour and good count")
    pour.add_argument("code")
    pour.add_argument("--poured", required=True, type=int)
    pour.add_argument("--good", required=True, type=int)
    pour.add_argument("--poured-on")
    grp.add_parser("submit", help="submit samples to the customer").add_argument("code")
    decide = grp.add_parser("decide", help="customer approval or rejection")
    decide.add_argument("code")
    decide.add_argument("decision", choices=("approved", "rejected"))
    decide.add_argument("--findings", default="")
    decide.add_argument("--decided-on")
    grp.add_parser("report", help="trials by status, yield, approved parts")
    return {"trial": _trial}


def _trial(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.trial_command
    if command == "add":
        return ok(
            trials.create_trial(
                store,
                config.actor,
                args.code,
                args.customer,
                args.part,
                args.quantity,
                alloy_code=args.alloy,
                planned_on=args.planned_on,
            )
        )
    if command == "show":
        return ok(trials.get_trial(store, args.code))
    if command == "pour":
        return ok(
            trials.pour_trial(
                store, config.actor, args.code, args.poured, args.good, args.poured_on
            )
        )
    if command == "submit":
        return ok(trials.set_trial_status(store, config.actor, args.code, "submitted"))
    if command == "decide":
        return ok(
            trials.decide_trial(
                store,
                config.actor,
                args.code,
                args.decision,
                findings=args.findings,
                decided_on=args.decided_on,
            )
        )
    return ok(trials.trial_report(store))
