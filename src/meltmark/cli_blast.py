"""Shot-blast commands: machines, runs, media top-ups and the
consumption report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import blast, specs
from meltmark.cli_common import COST_CENTS_ARG as _COST_CENTS
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import QUANTITY_ARG as _QUANTITY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_BLAST_COMMANDS: tuple[Command, ...] = (
    (
        "machine-create",
        "register a blast machine with media and profile window",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"required": True, "choices": specs.BLAST_MACHINE_KINDS}),
        ("--media-kind", {"required": True, "choices": specs.MEDIA_KINDS}),
        ("--media-size-milli-mm", {"required": True, "type": int}),
        ("--wheel-kw-milli", {"type": int, "default": 0}),
        ("--profile-min-milli-mm", {"type": int, "default": 0}),
        ("--profile-max-milli-mm", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "machine-list",
        "list blast machines",
        ("--kind", {"choices": specs.BLAST_MACHINE_KINDS}),
        ("--status", {"choices": specs.BLAST_MACHINE_STATUSES}),
    ),
    ("machine-show", "show a machine with runs and top-ups", "code"),
    (
        "machine-status",
        "move a machine to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.BLAST_MACHINE_STATUSES}),
    ),
    (
        "run-record",
        "record a blast run; profile verdict derived",
        ("--code", _REQ),
        ("--machine", _REQ),
        ("--part", _REQ),
        _QUANTITY,
        ("--minutes", {"required": True, "type": int}),
        ("--grade", {"required": True, "choices": specs.CLEANLINESS_GRADES}),
        ("--profile-milli-mm", {"type": int, "default": 0}),
        ("--run-on", _EMPTY),
    ),
    (
        "topup-record",
        "record a media top-up",
        ("--code", _REQ),
        ("--machine", _REQ),
        ("--kg", {"required": True, "type": int}),
        ("--topped-on", _EMPTY),
        _COST_CENTS,
        ("--notes", _EMPTY),
    ),
    ("report", "blast report: failed runs and media consumption"),
)


def _machine_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        blast.register_machine(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            a.media_kind,
            a.media_size_milli_mm,
            wheel_kw_milli=a.wheel_kw_milli,
            profile_min_milli_mm=a.profile_min_milli_mm,
            profile_max_milli_mm=a.profile_max_milli_mm,
            notes=a.notes,
        )
    )


def _run_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = blast.record_run(
        s,
        c.actor,
        a.code,
        a.machine,
        a.part,
        a.quantity,
        a.minutes,
        a.grade,
        profile_milli_mm=a.profile_milli_mm,
        run_on=a.run_on or None,
    )
    return result, 1 if result["recorded_run"]["verdict"] == "fail" else 0


def _topup_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        blast.top_up_media(
            s,
            c.actor,
            a.code,
            a.machine,
            a.kg,
            topped_on=a.topped_on or None,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    )


_BLAST_ACTIONS: Actions = {
    "machine-create": _machine_create,
    "machine-list": lambda s, c, a: ok({"machines": blast.machines(s, a.kind, a.status)}),
    "machine-show": lambda s, c, a: ok(blast.machine(s, a.code)),
    "machine-status": lambda s, c, a: ok(blast.set_machine_status(s, c.actor, a.code, a.status)),
    "run-record": _run_record,
    "topup-record": _topup_record,
    "report": lambda s, c, a: ok(blast.blast_report(s)),
}

register = group_register(
    "blast", "shot blast and surface preparation", "blast_command", _BLAST_COMMANDS, _BLAST_ACTIONS
)
