"""Pipeline commands: the import-run lineage record, so an
operator can see which bundles landed, which completed and
which partial runs may be retried."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import pipeline, specs
from meltmark.cli_common import (
    Actions,
    Command,
    group_register,
    list_action,
    report_action,
    show_action,
)

_COMMANDS: tuple[Command, ...] = (
    (
        "run-list",
        "list recorded bundle import runs, newest last",
        ("--status", {"choices": specs.IMPORT_RUN_STATUSES}),
    ),
    ("run-show", "show one import run by its code", "code"),
    ("report", "import run counts, rows landed and retryable partial runs"),
)

_ACTIONS: Actions = {
    "run-list": list_action("import_runs", pipeline.list_import_runs, "status"),
    "run-show": show_action(pipeline.get_import_run),
    "report": report_action(pipeline.report, "retryable"),
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the pipeline command group."""
    return group_register(
        "pipeline", "bundle pipeline lineage", "pipeline_command", _COMMANDS, _ACTIONS
    )(sub)
