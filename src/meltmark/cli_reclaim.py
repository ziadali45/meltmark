"""Sand-reclamation commands: reclaimers, batches judged on
recovery and LOI, energy use and the reclaim report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import reclaim, specs
from meltmark.cli_common import COST_CENTS_ARG as _COST_CENTS
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_RECLAIM_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "register a sand reclaimer with quality limits",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"required": True, "choices": specs.RECLAIMER_KINDS}),
        ("--capacity-kg-per-hour", {"required": True, "type": int}),
        ("--recovery-min-bp", {"type": int, "default": 8000}),
        ("--loi-max-bp", {"type": int, "default": 100}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list sand reclaimers",
        ("--kind", {"choices": specs.RECLAIMER_KINDS}),
        ("--status", {"choices": specs.RECLAIMER_STATUSES}),
    ),
    ("show", "show a reclaimer with batches and energy", "code"),
    (
        "status",
        "move a reclaimer to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.RECLAIMER_STATUSES}),
    ),
    (
        "batch-record",
        "record a reclamation batch",
        ("--code", _REQ),
        ("--reclaimer", _REQ),
        ("--input-kg", {"required": True, "type": int}),
        ("--output-kg", {"required": True, "type": int}),
        ("--loi-bp", {"type": int, "default": 0}),
        ("--run-on", _EMPTY),
    ),
    (
        "energy-record",
        "record reclaimer energy use",
        ("--code", _REQ),
        ("--reclaimer", _REQ),
        ("--kwh-milli", {"required": True, "type": int}),
        ("--used-on", _EMPTY),
        _COST_CENTS,
        ("--notes", _EMPTY),
    ),
    ("report", "sand reclamation report"),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        reclaim.register_reclaimer(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            a.capacity_kg_per_hour,
            recovery_min_bp=a.recovery_min_bp,
            loi_max_bp=a.loi_max_bp,
            notes=a.notes,
        )
    )


def _batch_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = reclaim.record_batch(
        s,
        c.actor,
        a.code,
        a.reclaimer,
        a.input_kg,
        a.output_kg,
        loi_bp=a.loi_bp,
        run_on=a.run_on or None,
    )
    return result, 1 if result["recorded_batch"]["verdict"] == "action_required" else 0


def _energy_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        reclaim.record_energy(
            s,
            c.actor,
            a.code,
            a.reclaimer,
            a.kwh_milli,
            used_on=a.used_on or None,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    )


_RECLAIM_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"reclaimers": reclaim.reclaimers(s, a.kind, a.status)}),
    "show": lambda s, c, a: ok(reclaim.reclaimer(s, a.code)),
    "status": lambda s, c, a: ok(reclaim.set_reclaimer_status(s, c.actor, a.code, a.status)),
    "batch-record": _batch_record,
    "energy-record": _energy_record,
    "report": lambda s, c, a: ok(reclaim.reclaim_report(s)),
}

register = group_register(
    "reclaim", "sand reclamation", "reclaim_command", _RECLAIM_COMMANDS, _RECLAIM_ACTIONS
)
