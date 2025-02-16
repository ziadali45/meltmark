"""Microstructure sample commands: prepare, record fields, rate."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import microstructure, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "prepare a microstructure sample",
        ("--code", _REQ),
        ("--prepared-on", _EMPTY),
        ("--heat", _EMPTY),
        ("--part", _EMPTY),
        ("--alloy", _EMPTY),
        ("--location", _EMPTY),
        ("--etchant", {"choices": specs.ETCHANTS, "default": "nital"}),
        ("--target-nodularity-bp", {"type": int, "default": 0}),
        ("--ferrite-min-bp", {"type": int, "default": 0}),
        ("--ferrite-max-bp", {"type": int, "default": 10_000}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list microstructure samples",
        ("--heat", _EMPTY),
        ("--status", {"choices": specs.MICRO_SAMPLE_STATUSES}),
    ),
    ("show", "show a sample with fields", "code"),
    (
        "field",
        "record one microscope field",
        ("--code", _REQ),
        ("--sample", _REQ),
        ("--magnification", {"type": int, "required": True}),
        ("--form", {"required": True, "choices": specs.GRAPHITE_FORMS}),
        ("--size", {"type": int, "required": True}),
        ("--nodularity-bp", {"type": int, "required": True}),
        ("--ferrite-bp", {"type": int, "required": True}),
        ("--pearlite-bp", {"type": int, "required": True}),
    ),
    ("rate", "rate a sample from its fields", "code", "--rated-on"),
    ("report", "microstructure pass-rate report"),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        microstructure.create_sample(
            s,
            c.actor,
            a.code,
            prepared_on=a.prepared_on or None,
            heat_code=a.heat or None,
            part_number=a.part,
            alloy_code=a.alloy,
            location=a.location,
            etchant=a.etchant,
            target_nodularity_bp=a.target_nodularity_bp,
            ferrite_min_bp=a.ferrite_min_bp,
            ferrite_max_bp=a.ferrite_max_bp,
            notes=a.notes,
        )
    )


def _field(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        microstructure.record_field(
            s,
            c.actor,
            a.code,
            a.sample,
            a.magnification,
            a.form,
            a.size,
            a.nodularity_bp,
            a.ferrite_bp,
            a.pearlite_bp,
        )
    )


def _rate(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = microstructure.rate_sample(s, c.actor, a.code, a.rated_on)
    return result, 1 if result["verdict"] == "fail" else 0


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = microstructure.microstructure_report(s)
    return report, 1 if report["failed"] else 0


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok(
        {"samples": microstructure.list_samples(s, a.heat or None, a.status)}
    ),
    "show": lambda s, c, a: ok(microstructure.get_sample(s, a.code)),
    "field": _field,
    "rate": _rate,
    "report": _report,
}

register = group_register(
    "microstructure", "microstructure samples", "microstructure_command", _COMMANDS, _ACTIONS
)
