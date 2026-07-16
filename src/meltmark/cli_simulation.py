"""Casting simulation commands: runs, findings, the approval
gate, poured actuals and the model-accuracy report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import simulation, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import QUANTITY_ARG as _QUANTITY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COMMANDS: tuple[Command, ...] = (
    (
        "run-create",
        "record a simulation run with predicted defect rates",
        ("--code", _REQ),
        ("--part", _REQ),
        ("--alloy", _REQ),
        ("--pouring-temp-c", {"required": True, "type": int}),
        ("--mould-temp-c", {"required": True, "type": int}),
        ("--predicted-shrinkage-bp", {"required": True, "type": int}),
        ("--predicted-porosity-bp", {"required": True, "type": int}),
        ("--software", _EMPTY),
        ("--mesh-elements", {"type": int, "default": 0}),
        ("--run-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "run-list",
        "list simulation runs",
        ("--part", _EMPTY),
        ("--status", {"choices": specs.SIMULATION_STATUSES}),
    ),
    ("run-show", "show one run with findings and actuals", "code"),
    (
        "finding-add",
        "flag a predicted defect location",
        ("--code", _REQ),
        ("--run", _REQ),
        ("--kind", {"required": True, "choices": specs.SIMULATION_FINDING_KINDS}),
        ("--severity-bp", {"required": True, "type": int}),
        ("--location", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "finding-disposition",
        "accept or mitigate one finding",
        "code",
        ("--disposition", {"required": True, "choices": specs.SIMULATION_DISPOSITIONS}),
    ),
    (
        "run-decide",
        "complete, approve or reject a run; approval needs no open findings",
        "code",
        ("--decision", {"required": True, "choices": specs.SIMULATION_STATUSES}),
    ),
    (
        "actual-record",
        "compare poured castings with the prediction",
        ("--code", _REQ),
        ("--run", _REQ),
        _QUANTITY,
        ("--actual-porosity-bp", {"required": True, "type": int}),
        ("--lot", _EMPTY),
        ("--scrap-quantity", {"type": int, "default": 0}),
        ("--compared-on", _EMPTY),
    ),
    ("report", "model accuracy by alloy and approval backlog"),
)


def _run_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        simulation.create_run(
            s,
            c.actor,
            a.code,
            a.part,
            a.alloy,
            a.pouring_temp_c,
            a.mould_temp_c,
            a.predicted_shrinkage_bp,
            a.predicted_porosity_bp,
            software=a.software,
            mesh_elements=a.mesh_elements,
            run_on=a.run_on or None,
            notes=a.notes,
        )
    )


def _finding_add(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = simulation.add_finding(
        s, c.actor, a.code, a.run, a.kind, a.severity_bp,
        location=a.location, notes=a.notes,
    )  # fmt: skip
    return result, 1 if a.severity_bp > 100 else 0


def _actual_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = simulation.record_actual(
        s,
        c.actor,
        a.code,
        a.run,
        a.quantity,
        a.actual_porosity_bp,
        lot_code=a.lot,
        scrap_quantity=a.scrap_quantity,
        compared_on=a.compared_on or None,
    )
    verdict = result["actuals"][-1]["verdict"]
    return result, 1 if verdict == "inaccurate" else 0


_ACTIONS: Actions = {
    "run-create": _run_create,
    "run-list": lambda s, c, a: ok({"runs": simulation.list_runs(s, a.part or None, a.status)}),
    "run-show": lambda s, c, a: ok(simulation.get_run(s, a.code)),
    "finding-add": _finding_add,
    "finding-disposition": lambda s, c, a: ok(
        simulation.disposition_finding(s, c.actor, a.code, a.disposition)
    ),
    "run-decide": lambda s, c, a: ok(simulation.decide_run(s, c.actor, a.code, a.decision)),
    "actual-record": _actual_record,
    "report": lambda s, c, a: ok(simulation.simulation_report(s)),
}

register = group_register(
    "simulation", "casting simulation", "simulation_command", _COMMANDS, _ACTIONS
)
