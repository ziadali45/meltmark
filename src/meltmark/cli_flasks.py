"""Moulding flask commands: register, use log, repair
events and the fleet life report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import flasks, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("flasks", "moulding flasks")

group.add(
    "create",
    "register a moulding flask",
    ("--code", _REQ),
    ("--material", {"required": True, "choices": specs.FLASK_MATERIALS}),
    ("--length-mm", _REQ_INT),
    ("--width-mm", _REQ_INT),
    ("--depth-mm", _REQ_INT),
    ("--rated-uses", _REQ_INT),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        flasks.create_flask(
            s,
            c.actor,
            a.code,
            a.material,
            a.length_mm,
            a.width_mm,
            a.depth_mm,
            a.rated_uses,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    ),
)
group.listing(
    "list",
    "list flasks, optionally by status",
    "flasks",
    flasks.list_flasks,
    ("--status", {"choices": specs.FLASK_STATUSES}),
    filters=("status",),
)
group.showing("show", "show one flask with uses and events", flasks.get_flask)
group.status(
    "status", "move a flask between statuses", flasks.set_flask_status, specs.FLASK_STATUSES
)
group.add(
    "uses-record",
    "log moulding cycles against a flask",
    ("--code", _REQ),
    ("--flask", _REQ),
    ("--mould", _REQ),
    ("--uses", _REQ_INT),
    ("--used-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        flasks.record_uses(
            s,
            c.actor,
            a.code,
            a.flask,
            a.mould,
            a.uses,
            used_on=a.used_on or None,
            notes=a.notes,
        )
    ),
)
group.add(
    "event-record",
    "record inspection or repair work",
    ("--code", _REQ),
    ("--flask", _REQ),
    ("--event", {"required": True, "choices": specs.FLASK_EVENTS}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--event-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        flasks.record_event(
            s,
            c.actor,
            a.code,
            a.flask,
            a.event,
            cost_cents=a.cost_cents,
            event_on=a.event_on or None,
            notes=a.notes,
        )
    ),
)
group.reporting(
    "report",
    "fleet census, cost per use and inspection flags",
    flasks.report,
    "inspection_due",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the flasks command group."""
    return group.register(sub)
