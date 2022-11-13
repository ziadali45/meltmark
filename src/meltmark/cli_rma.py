"""Customer return (RMA) commands. Lines are LOT=QUANTITY pairs."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import rma, specs
from meltmark.cli_common import Handler, parse_assignments
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store


def _quantities(items: list[str]) -> dict[str, int]:
    parsed = parse_assignments(items, "lot quantity")
    quantities: dict[str, int] = {}
    for lot, quantity in parsed.items():
        try:
            quantities[lot] = int(quantity)
        except ValueError as exc:
            raise ValidationError(f"{lot} quantity must be an integer, got {quantity!r}") from exc
    return quantities


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    group = sub.add_parser("return", help="customer returns (RMA)")
    ret = group.add_subparsers(dest="return_command", required=True)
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
        return (
            rma.authorise_return(
                store,
                config.actor,
                args.code,
                args.shipment,
                _quantities(args.lines),
                args.reason,
                invoice_code=args.invoice,
                notes=args.notes,
            ),
            0,
        )
    if args.return_command == "show":
        return rma.get_return(store, args.code), 0
    if args.return_command == "list":
        return {"returns": rma.list_returns(store, args.status, args.customer)}, 0
    if args.return_command == "receive":
        return rma.receive_return(store, config.actor, args.code, _quantities(args.lines)), 0
    if args.return_command == "disposition":
        return (
            rma.set_disposition(
                store,
                config.actor,
                args.code,
                args.lot,
                args.disposition,
                credit_note_code=args.credit_note,
            ),
            0,
        )
    if args.return_command == "close":
        return rma.close_return(store, config.actor, args.code), 0
    if args.return_command == "reject":
        return rma.reject_return(store, config.actor, args.code, args.reason), 0
    return rma.return_rate_report(store), 0
