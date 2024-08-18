"""Production-planning commands: charge profiles, MRP runs and
shortages. Charge mass is kilograms on the command line, grams in
storage; shares and yield are percent."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import planning, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, SubParsers, add_command, dispatcher, group_subparsers, ok
from meltmark.cli_common import Handlers as _PlanningHandlers
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_grams

_GROUP = "planning"


def register(
    sub: SubParsers,
) -> _PlanningHandlers:
    """Register production planning and MRP commands."""
    grp = group_subparsers(sub, _GROUP, "production planning and MRP", "planning_command")
    add_command(grp, "profile-set", "set a part charge profile", ("--code", _REQ),
                ("--part", _REQ), ("--charge-kg", _REQ),
                ("--yield-pct", {"default": "100"}),
                ("--cores-per-casting", {"type": int, "default": 0}))  # fmt: skip
    add_command(grp, "profile-line", "set a material share on a profile", ("--code", _REQ),
                ("--part", _REQ),
                ("--material-kind", {"required": True, "choices": specs.MATERIAL_KINDS}),
                ("--share-pct", _REQ))  # fmt: skip
    add_command(grp, "profile-list", "list charge profiles")
    add_command(grp, "profile-show", "show one charge profile", "part")
    add_command(grp, "mrp-run", "explode open orders into requirements", ("--code", _REQ),
                ("--horizon-days", {"type": int, "default": 30}), "--as-of",
                ("--notes", _EMPTY))  # fmt: skip
    add_command(grp, "run-list", "list MRP runs",
                ("--status", {"choices": specs.MRP_RUN_STATUSES}))  # fmt: skip
    add_command(grp, "run-show", "show an MRP run with requirements", "code")
    add_command(grp, "run-set-status", "firm or cancel a draft MRP run", "code",
                ("status", {"choices": specs.MRP_RUN_STATUSES}))  # fmt: skip
    add_command(grp, "shortages", "shortages from a run or latest firmed", "--run")
    return {_GROUP: dispatcher(_ACTIONS, "planning_command")}


def _shortages(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = planning.shortage_report(s, a.run)
    return report, 1 if report["shortages"] else 0


_ACTIONS: Actions = {
    "profile-set": lambda s, c, a: ok(
        planning.set_profile(
            s,
            c.actor,
            a.code,
            a.part,
            parse_grams(a.charge_kg),
            yield_bp=parse_bp(a.yield_pct),
            cores_per_casting=a.cores_per_casting,
        )
    ),
    "profile-line": lambda s, c, a: ok(
        planning.set_profile_line(
            s, c.actor, a.code, a.part, a.material_kind, parse_bp(a.share_pct)
        )
    ),
    "profile-list": lambda s, c, a: ok({"profiles": planning.list_profiles(s)}),
    "profile-show": lambda s, c, a: ok(planning.get_profile(s, a.part)),
    "mrp-run": lambda s, c, a: ok(
        planning.run_mrp(
            s, c.actor, a.code, horizon_days=a.horizon_days, as_of=a.as_of, notes=a.notes
        )
    ),
    "run-list": lambda s, c, a: ok({"runs": planning.list_runs(s, a.status)}),
    "run-show": lambda s, c, a: ok(planning.get_run(s, a.code)),
    "run-set-status": lambda s, c, a: ok(planning.set_run_status(s, c.actor, a.code, a.status)),
    "shortages": _shortages,
}
