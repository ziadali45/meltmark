"""Customer return (RMA) commands. Lines are LOT=QUANTITY pairs."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import rma, specs
from meltmark.cli_common import Handler, group_subparsers, ok, parse_int_assignments
from meltmark.config import Config
from meltmark.store import Store


def _quantities(items: list[str]) -> dict[str, int]:
    return parse_int_assignments(items, "lot quantity", "an integer")


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    ret = group_subparsers(sub, "return", "customer returns (RMA)", "return_command")
    authorise = ret.add_parser("authorise", help="authorise a return against a shipment")
    authorise.add_argument("--code", required=True)
    authorise.add_argument("--shipment", required=True)
    authorise.add_argument("--reason", required=True, choices=specs.REASON_CODES)
    authorise.add_argument("--invoice")
    authorise.add_argument("--notes", default="")
    authorise.add_argument("lines", nargs="+", metavar="LOT=QTY")
    ret.add_parser("show", help="show one return with its lines").add_argument("code")
    listing = ret.add_parser("list", help="list customer returns")
    listing.add_argument("--status", choices=specs.RMA_STATUSES)
    listing.add_argument("--customer")
    receive = ret.add_parser("receive", help="record received quantities per lot")
    receive.add_argument("code")
    receive.add_argument("lines", nargs="+", metavar="LOT=QTY")
    disposition = ret.add_parser("disposition", help="disposition one received lot")
    disposition.add_argument("code")
    disposition.add_argument("--lot", required=True)
    disposition.add_argument("--disposition", required=True, choices=specs.RMA_DISPOSITIONS)
    disposition.add_argument("--credit-note")
    ret.add_parser("close", help="close a fully dispositioned return").add_argument("code")
    reject = ret.add_parser("reject", help="reject an authorised return before receipt")
    reject.add_argument("code")
    reject.add_argument("--reason", required=True)
    ret.add_parser("report", help="return rate by customer and alloy")
    return {"return": _return}


def _return(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.return_command == "authorise":
        return ok(
            rma.authorise_return(
                store,
                config.actor,
                args.code,
                args.shipment,
                _quantities(args.lines),
                args.reason,
                invoice_code=args.invoice,
                notes=args.notes,
            )
        )
    if args.return_command == "show":
        return ok(rma.get_return(store, args.code))
    if args.return_command == "list":
        return ok({"returns": rma.list_returns(store, args.status, args.customer)})
    if args.return_command == "receive":
        return ok(rma.receive_return(store, config.actor, args.code, _quantities(args.lines)))
    if args.return_command == "disposition":
        return ok(
            rma.set_disposition(
                store,
                config.actor,
                args.code,
                args.lot,
                args.disposition,
                credit_note_code=args.credit_note,
            )
        )
    if args.return_command == "close":
        return ok(rma.close_return(store, config.actor, args.code))
    if args.return_command == "reject":
        return ok(rma.reject_return(store, config.actor, args.code, args.reason))
    return ok(rma.return_rate_report(store))
