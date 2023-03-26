"""Engineering commands: part revisions, change requests/orders,
impacts, and the change report. Dispatch is a table, not a chain."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import Any

from meltmark import engineering, specs
from meltmark.cli_common import Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_Action = Callable[[Store, Config, argparse.Namespace], tuple[Any, int]]
_REQ = {"required": True}


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    eng = group_subparsers(
        sub, "engineering", "part revisions and change control", "engineering_command"
    )
    add_command(
        eng, "revision-add", "register a draft part revision",
        ("--code", _REQ), ("--part", _REQ), ("--revision", _REQ),
        ("--description", {"default": ""}), ("--serial-cut-in", {"default": ""}),
    )  # fmt: skip
    add_command(eng, "revision-list", "list part revisions", "--part",
                ("--status", {"choices": specs.REVISION_STATUSES}))  # fmt: skip
    add_command(eng, "revision-show", "show one part revision", "code")
    add_command(eng, "revision-activate", "activate a draft revision", "code",
                "--effective-from", ("--serial-cut-in", {"default": ""}))  # fmt: skip
    add_command(eng, "revision-obsolete", "withdraw a revision", "code")
    add_command(eng, "revision-current", "revision in force for a part", "part", "--as-of")
    add_command(
        eng, "change-add", "open a change request or order",
        ("--code", _REQ), ("--title", _REQ), ("--part", _REQ), ("--to-revision", _REQ),
        ("--reason", _REQ), ("--kind", {"default": "request", "choices": specs.CHANGE_KINDS}),
        ("--from-revision", {"default": ""}), ("--requested-by", {"default": ""}),
    )  # fmt: skip
    add_command(eng, "change-list", "list engineering changes",
                ("--status", {"choices": specs.CHANGE_STATUSES}), "--part")  # fmt: skip
    add_command(eng, "change-show", "show a change with its impacts", "code")
    add_command(
        eng, "change-transition", "submit, approve, reject or cancel a change",
        "code", ("status", {"choices": specs.CHANGE_STATUSES}),
        ("--approved-by", {"default": ""}), ("--decision-reason", {"default": ""}),
        "--effective-from", ("--serial-cut-in", {"default": ""}),
    )  # fmt: skip
    add_command(eng, "change-implement", "implement an approved change", "code",
                "--effective-from", ("--serial-cut-in", {"default": ""}))  # fmt: skip
    add_command(
        eng, "impact-add", "record a change impact",
        ("--code", _REQ), ("--change", _REQ),
        ("--area", {"required": True, "choices": specs.IMPACT_AREAS}), ("--detail", _REQ),
        ("--disposition", {"default": "none", "choices": specs.IMPACT_DISPOSITIONS}),
        ("--owner", {"default": ""}),
    )  # fmt: skip
    add_command(eng, "impact-complete", "close a change impact", "code",
                ("--completed-by", {"default": ""}))  # fmt: skip
    add_command(eng, "impact-report", "impact picture for one change", "code")
    add_command(eng, "report", "engineering change report", "--as-of")
    return {"engineering": _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.engineering_command](store, config, args)


_ACTIONS: dict[str, _Action] = {
    "revision-add": lambda s, c, a: ok(
        engineering.register_revision(
            s, c.actor, a.code, a.part, a.revision, a.description, a.serial_cut_in
        )
    ),
    "revision-list": lambda s, c, a: ok(
        {"revisions": engineering.list_revisions(s, a.part, a.status)}
    ),
    "revision-show": lambda s, c, a: ok(engineering.get_revision(s, a.code)),
    "revision-activate": lambda s, c, a: ok(
        engineering.activate_revision(s, c.actor, a.code, a.effective_from, a.serial_cut_in)
    ),
    "revision-obsolete": lambda s, c, a: ok(engineering.obsolete_revision(s, c.actor, a.code)),
    "revision-current": lambda s, c, a: ok(
        {"part_number": a.part, "current": engineering.current_revision(s, a.part, a.as_of)}
    ),
    "change-add": lambda s, c, a: ok(
        engineering.create_change(
            s,
            c.actor,
            a.code,
            a.title,
            a.part,
            a.to_revision,
            a.reason,
            kind=a.kind,
            from_revision=a.from_revision,
            requested_by=a.requested_by,
        )
    ),
    "change-list": lambda s, c, a: ok({"changes": engineering.list_changes(s, a.status, a.part)}),
    "change-show": lambda s, c, a: ok(engineering.get_change(s, a.code)),
    "change-transition": lambda s, c, a: ok(
        engineering.transition_change(
            s,
            c.actor,
            a.code,
            a.status,
            approved_by=a.approved_by,
            decision_reason=a.decision_reason,
            effective_from=a.effective_from,
            serial_cut_in=a.serial_cut_in,
        )
    ),
    "change-implement": lambda s, c, a: ok(
        engineering.implement_change(s, c.actor, a.code, a.effective_from, a.serial_cut_in)
    ),
    "impact-add": lambda s, c, a: ok(
        engineering.add_impact(
            s, c.actor, a.code, a.change, a.area, a.detail, a.disposition, a.owner
        )
    ),
    "impact-complete": lambda s, c, a: ok(
        engineering.complete_impact(s, c.actor, a.code, a.completed_by)
    ),
    "impact-report": lambda s, c, a: ok(engineering.impact_report(s, a.code)),
    "report": lambda s, c, a: ok(engineering.engineering_report(s, a.as_of)),
}
