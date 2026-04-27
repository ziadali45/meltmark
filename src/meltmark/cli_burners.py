"""Burner commands: registration, flue readings, safeguard
safety tests and the burner report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import burners, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("burner", "burners and gas trains")

group.calling(
    "create",
    "register a burner with its combustion window",
    burners.create_burner,
    ("--code", _REQ),
    ("--name", _REQ),
    ("--kind", {"required": True, "choices": specs.BURNER_KINDS}),
    ("--rated-kw-milli", _REQ_INT),
    ("--furnace", _EMPTY),
    ("--oxygen-min-bp", {"type": int, "default": 100}),
    ("--oxygen-max-bp", {"type": int, "default": 400}),
    ("--co-max-ppm", {"type": int, "default": 100}),
    ("--safety-test-interval-days", {"type": int, "default": 90}),
    ("--notes", _EMPTY),
    fields=("code", "name", "kind", "rated_kw_milli"),
    kwargs=(
        "oxygen_min_bp",
        "oxygen_max_bp",
        "co_max_ppm",
        "safety_test_interval_days",
        "notes",
    ),
    renames={"furnace": "furnace_code"},
)
group.listing(
    "list",
    "list burners",
    "burners",
    burners.list_burners,
    ("--kind", {"choices": specs.BURNER_KINDS}),
    ("--status", {"choices": specs.BURNER_STATUSES}),
    filters=("kind", "status"),
)
group.showing("show", "show a burner with readings and safety tests", burners.get_burner)
group.status(
    "status", "move a burner to a new status", burners.set_burner_status, specs.BURNER_STATUSES
)


def _flue_record(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    result = burners.record_flue_reading(
        s,
        c.actor,
        a.code,
        a.burner,
        a.oxygen_bp,
        co_ppm=a.co_ppm,
        flue_temp_c=a.flue_temp_c,
        read_on=a.read_on or None,
    )
    verdict = result["recorded_reading"]["verdict"]
    return result, 1 if verdict in ("unsafe", "inefficient") else 0


group.add(
    "flue-record",
    "record a flue-gas reading; verdict derived",
    ("--code", _REQ),
    ("--burner", _REQ),
    ("--oxygen-bp", _REQ_INT),
    ("--co-ppm", {"type": int, "default": 0}),
    ("--flue-temp-c", {"type": int, "default": 0}),
    ("--read-on", _EMPTY),
    action=_flue_record,
)
group.calling(
    "safety-test",
    "record a flame-safeguard safety test",
    burners.record_safety_test,
    ("--code", _REQ),
    ("--burner", _REQ),
    ("--kind", {"required": True, "choices": specs.SAFETY_TEST_KINDS}),
    ("--result", {"required": True, "choices": specs.SAFETY_TEST_RESULTS}),
    ("--tested-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "burner", "kind", "result"),
    kwargs=("notes",),
    optional=("tested_on",),
    bad_field="result",
    bad_values=("fail",),
)
group.add(
    "report",
    "burner report: flagged flue and overdue safeguards",
    ("--as-of", _EMPTY),
    action=lambda s, c, a: ok(burners.burner_report(s, a.as_of or None)),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the burner command group."""
    return group.register(sub)
