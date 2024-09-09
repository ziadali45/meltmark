"""Customer-specific requirement commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import customer_requirements, specs
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, "csr", "customer-specific requirements", "csr_command")
    add = grp.add_parser("add", help="record a customer-specific requirement")
    add.add_argument("--code", required=True)
    add.add_argument("--customer", required=True)
    add.add_argument("--category", required=True, choices=specs.CSR_CATEGORIES)
    add.add_argument("--requirement", required=True)
    add.add_argument("--source-document", default="")
    add.add_argument("--review-due-on")
    grp.add_parser("show", help="show one requirement").add_argument("code")
    listing = grp.add_parser("list", help="list requirements")
    listing.add_argument("--customer")
    listing.add_argument("--status", choices=specs.CSR_STATUSES)
    advance = grp.add_parser("advance", help="implement, verify or waive")
    advance.add_argument("code")
    advance.add_argument("status", choices=specs.CSR_STATUSES)
    advance.add_argument("--implementation", default="")
    advance.add_argument("--reviewed-on")
    report = grp.add_parser("report", help="unimplemented and overdue CSRs")
    report.add_argument("--as-of")
    return {"csr": _csr}


def _csr(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.csr_command
    if command == "add":
        return ok(
            customer_requirements.create_requirement(
                store,
                config.actor,
                args.code,
                args.customer,
                args.category,
                args.requirement,
                source_document=args.source_document,
                review_due_on=args.review_due_on,
            )
        )
    if command == "show":
        return ok(customer_requirements.get_requirement(store, args.code))
    if command == "list":
        rows = customer_requirements.list_requirements(store, args.customer, args.status)
        return ok({"requirements": rows})
    if command == "advance":
        return ok(
            customer_requirements.advance_requirement(
                store,
                config.actor,
                args.code,
                args.status,
                implementation=args.implementation,
                reviewed_on=args.reviewed_on,
            )
        )
    result = customer_requirements.requirement_report(store, args.as_of)
    flagged = bool(result["unimplemented"] or result["overdue_reviews"])
    return result, 1 if flagged else 0
