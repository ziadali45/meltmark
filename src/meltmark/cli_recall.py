"""Recall commands: forward scope, mock-recall drills and history."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import recall, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_GROUP = "recall"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    rec = group_subparsers(sub, _GROUP, "recall scope and drills", "recall_command")
    add_command(rec, "scope", "forward trace and reconciliation for a scope",
                ("scope_kind", {"choices": specs.RECALL_SCOPES}), "scope_ref")  # fmt: skip
    add_command(rec, "drill-start", "open a mock-recall drill", ("--code", _REQ),
                ("--scope-kind", {"required": True, "choices": specs.RECALL_SCOPES}),
                ("--scope-ref", _REQ), "--started-at")  # fmt: skip
    add_command(rec, "drill-complete", "close a drill with reconciliation", "code",
                ("--findings", _EMPTY), "--completed-at")  # fmt: skip
    add_command(rec, "drill-list", "list recall drills",
                ("--status", {"choices": specs.RECALL_STATUSES}))  # fmt: skip
    add_command(rec, "report", "recall drill history and pass rate")
    return {_GROUP: _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.recall_command](store, config, args)


def _scope(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    scope = recall.recall_scope(store, args.scope_kind, args.scope_ref)
    return scope, 1 if scope["reconciliation"]["quantity_unaccounted"] else 0


def _complete(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    drill = recall.complete_drill(
        store, config.actor, args.code, findings=args.findings,
        completed_at=args.completed_at,
    )  # fmt: skip
    return drill, 1 if drill["status"] == "failed" else 0


_ACTIONS: dict[str, Action] = {
    "scope": _scope,
    "drill-start": lambda s, c, a: ok(
        recall.start_drill(s, c.actor, a.code, a.scope_kind, a.scope_ref, started_at=a.started_at)
    ),
    "drill-complete": _complete,
    "drill-list": lambda s, c, a: ok({"drills": recall.list_drills(s, a.status)}),
    "report": lambda s, c, a: ok(recall.recall_report(s)),
}
