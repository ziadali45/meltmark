"""Steam-trap commands: register, surveys with priced
losses, repairs with payback, failure census."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, steam_traps
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("steam-traps", "steam traps")

group.add(
    "trap-create",
    "register a steam trap on its line",
    ("--code", _REQ),
    ("--location", _REQ),
    ("--kind", {"required": True, "choices": specs.TRAP_KINDS}),
    ("--orifice-mm", _REQ_INT),
    ("--pressure-kpa", _REQ_INT),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        steam_traps.create_trap(
            s, c.actor, a.code, a.location, a.kind, a.orifice_mm, a.pressure_kpa, notes=a.notes
        )
    ),
)
group.listing(
    "trap-list",
    "list traps with latest condition and priced loss",
    "steam_traps",
    steam_traps.list_traps,
    ("--status", {"choices": specs.TRAP_STATUSES}),
    filters=("status",),
)
group.showing("trap-show", "show one trap with surveys and repairs", steam_traps.get_trap)
group.status(
    "trap-status", "move a trap to a new status", steam_traps.set_trap_status, specs.TRAP_STATUSES
)
group.add(
    "survey-record",
    "survey a trap and price its steam loss",
    ("--code", _REQ),
    ("--trap", _REQ),
    ("--condition", {"required": True, "choices": specs.TRAP_CONDITIONS}),
    ("--surveyed-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        steam_traps.record_survey(
            s,
            c.actor,
            a.code,
            a.trap,
            a.condition,
            surveyed_on=a.surveyed_on or None,
            notes=a.notes,
        )
    ),
)
group.add(
    "repair-record",
    "repair a trap and report the payback",
    ("--code", _REQ),
    ("--trap", _REQ),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--repaired-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        steam_traps.record_repair(
            s,
            c.actor,
            a.code,
            a.trap,
            cost_cents=a.cost_cents,
            repaired_on=a.repaired_on or None,
            notes=a.notes,
        )
    ),
)
group.reporting(
    "report",
    "failure census, priced losses, stale surveys",
    steam_traps.report,
    "failed_open",
    "failed_closed",
    "survey_stale",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the steam-trap command group."""
    return group.register(sub)
