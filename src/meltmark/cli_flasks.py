"""Moulding flask commands: register, use log, repair
events and the fleet life report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import flasks, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("flasks", "moulding flasks")

group.calling(
    "create",
    "register a moulding flask",
    flasks.create_flask,
    ("--code", _REQ),
    ("--material", {"required": True, "choices": specs.FLASK_MATERIALS}),
    ("--length-mm", _REQ_INT),
    ("--width-mm", _REQ_INT),
    ("--depth-mm", _REQ_INT),
    ("--rated-uses", _REQ_INT),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "material", "length_mm", "width_mm", "depth_mm", "rated_uses"),
    kwargs=("cost_cents", "notes"),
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
group.calling(
    "uses-record",
    "log moulding cycles against a flask",
    flasks.record_uses,
    ("--code", _REQ),
    ("--flask", _REQ),
    ("--mould", _REQ),
    ("--uses", _REQ_INT),
    ("--used-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "flask", "mould", "uses"),
    kwargs=("notes",),
    optional=("used_on",),
)
group.calling(
    "event-record",
    "record inspection or repair work",
    flasks.record_event,
    ("--code", _REQ),
    ("--flask", _REQ),
    ("--event", {"required": True, "choices": specs.FLASK_EVENTS}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--event-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "flask", "event"),
    kwargs=("cost_cents", "notes"),
    optional=("event_on",),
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
