"""Measurement system analysis commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import msa, specs
from meltmark.cli_common import (
    EMPTY_DEFAULT,
    REQUIRED,
    Action,
    Handler,
    add_command,
    group_subparsers,
    ok,
)
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_milli

_R = REQUIRED
_E = EMPTY_DEFAULT
_GROUP = "msa"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "measurement system analysis", "msa_command")
    add_command(
        grp, "study", "open a measurement study",
        ("--code", _R), ("--instrument", _R), ("--characteristic", _R),
        ("--tolerance", _R),
        ("--kind", {"choices": specs.MSA_STUDY_KINDS, "default": "gage_rr"}),
        ("--unit", _E), "--studied-on",
    )  # fmt: skip
    add_command(
        grp, "list", "list measurement studies", "--instrument",
        ("--verdict", {"choices": specs.MSA_VERDICTS}),
    )  # fmt: skip
    add_command(grp, "show", "show a study with readings", "code")
    add_command(
        grp, "reading", "record one study reading",
        ("--code", _R), ("--study", _R), ("--part", _R), ("--operator", _R),
        ("--trial", {"required": True, "type": int}), ("--reading", _R),
    )  # fmt: skip
    add_command(grp, "analyse", "close a study with its verdict", "code")
    add_command(grp, "report", "measurement system report")
    return {_GROUP: _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.msa_command](store, config, args)


def _study(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(msa.create_study(
        s, c.actor, a.code, a.instrument, a.characteristic,
        parse_milli(a.tolerance, "tolerance"), kind=a.kind, unit=a.unit,
        studied_on=a.studied_on,
    ))  # fmt: skip


def _reading(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(msa.record_reading(
        s, c.actor, a.code, a.study, a.part, a.operator, a.trial,
        parse_milli(a.reading, "reading"),
    ))  # fmt: skip


def _analyse(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = msa.analyse_study(s, c.actor, a.code)
    return result, 0 if result["verdict"] == "acceptable" else 1


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = msa.msa_report(s)
    return report, 1 if report["instruments_unacceptable"] else 0


_ACTIONS: dict[str, Action] = {
    "study": _study,
    "list": lambda s, c, a: ok({"studies": msa.list_studies(s, a.instrument, a.verdict)}),
    "show": lambda s, c, a: ok(msa.get_study(s, a.code)),
    "reading": _reading,
    "analyse": _analyse,
    "report": _report,
}
