"""Customer-site commands: consignment stock accounts, their
deliveries, withdrawals, returns and counts, and the stock
report. Freight groups join this module as they are built."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import consignment, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_CONSIGNMENT_COMMANDS: tuple[Command, ...] = (
    (
        "account-create",
        "open a consignment account for a part at a customer site",
        ("--code", _REQ),
        ("--customer", _REQ),
        ("--part", _REQ),
        ("--site", _EMPTY),
        ("--unit-price-cents", {"type": int, "default": 0}),
        ("--min-quantity", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "account-list",
        "list consignment accounts with book stock",
        ("--customer", _EMPTY),
        ("--status", {"choices": specs.CONSIGNMENT_STATUSES}),
    ),
    ("account-show", "show one account with its events", "code"),
    (
        "account-status",
        "move an account to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.CONSIGNMENT_STATUSES}),
    ),
    (
        "event-record",
        "record a delivery, withdrawal, return or count; exit 1 below minimum",
        ("--code", _REQ),
        ("--account", _REQ),
        ("--kind", {"required": True, "choices": specs.CONSIGNMENT_EVENT_KINDS}),
        ("--quantity", {"required": True, "type": int}),
        ("--event-on", _EMPTY),
        ("--reference", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "stock value, below-minimum accounts and count variances"),
)


def _event_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    account = consignment.record_event(
        s,
        c.actor,
        a.code,
        a.account,
        a.kind,
        a.quantity,
        event_on=a.event_on or None,
        reference=a.reference,
        notes=a.notes,
    )
    bad = account["below_minimum"] or bool(account["count_variance"])
    return account, 1 if bad else 0


def _consignment_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = consignment.report(s)
    bad = report["below_minimum"] or report["count_variances"]
    return report, 1 if bad else 0


_CONSIGNMENT_ACTIONS: Actions = {
    "account-create": lambda s, c, a: ok(
        consignment.create_account(
            s,
            c.actor,
            a.code,
            a.customer,
            a.part,
            site=a.site,
            unit_price_cents=a.unit_price_cents,
            min_quantity=a.min_quantity,
            notes=a.notes,
        )
    ),
    "account-list": lambda s, c, a: ok(
        {"accounts": consignment.list_accounts(s, a.customer or None, a.status)}
    ),
    "account-show": lambda s, c, a: ok(consignment.get_account(s, a.code)),
    "account-status": lambda s, c, a: ok(
        consignment.set_account_status(s, c.actor, a.code, a.status)
    ),
    "event-record": _event_record,
    "report": _consignment_report,
}

# Every customer-site group in this module, in help order.
_GROUPS = (
    (
        "consignment",
        "consignment stock at customer sites",
        "consignment_command",
        _CONSIGNMENT_COMMANDS,
        _CONSIGNMENT_ACTIONS,
    ),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register every customer-site group in this module."""
    handlers: dict[str, Any] = {}
    for group, help_text, dest, commands, actions in _GROUPS:
        handlers.update(group_register(group, help_text, dest, commands, actions)(sub))
    return handlers
