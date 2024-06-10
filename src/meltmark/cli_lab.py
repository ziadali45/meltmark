"""Melt chemistry lab commands. Readings are ELEMENT=PPM pairs; grades,
recovery and targets are percent."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import chemistry_capability, lab, specs
from meltmark.cli_common import Handler, group_subparsers, ok, parse_int_assignments
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    lab_sub = group_subparsers(sub, "lab", "melt chemistry lab", "lab_command")
    reading = lab_sub.add_parser("reading-add", help="record a spectrometer reading (ELEMENT=PPM)")
    reading.add_argument("--code", required=True)
    reading.add_argument("--heat", required=True)
    reading.add_argument("--kind", required=True, choices=specs.SAMPLE_KINDS)
    reading.add_argument("--taken-at")
    reading.add_argument("--notes", default="")
    reading.add_argument("elements", nargs="+", metavar="ELEMENT=PPM")
    readings = lab_sub.add_parser("reading-list", help="list spectrometer readings")
    readings.add_argument("--heat")
    readings.add_argument("--kind", choices=specs.SAMPLE_KINDS)
    for name, help_text in (
        ("correction-plan", "plan a ferroalloy correction addition"),
        ("correction-record", "record the planned correction as made"),
    ):
        correction = lab_sub.add_parser(name, help=help_text)
        if name == "correction-record":
            correction.add_argument("--code", required=True)
        correction.add_argument("--heat", required=True)
        correction.add_argument("--element", required=True)
        correction.add_argument("--grade", required=True, help="ferroalloy grade percent")
        correction.add_argument("--recovery", default="100", help="recovery percent")
        correction.add_argument("--target", help="target percent")
    decide = lab_sub.add_parser("decide", help="release or hold a heat on its final reading")
    decide.add_argument("--code", required=True)
    decide.add_argument("--heat", required=True)
    decide.add_argument("--decision", required=True, choices=specs.HEAT_DECISIONS)
    decide.add_argument("--reason", default="")
    lab_sub.add_parser("status", help="lab status and pour blocking for a heat").add_argument(
        "heat"
    )
    cert = lab_sub.add_parser("certificate", help="certificate of analysis for a heat or lot")
    cert.add_argument("code")
    cert.add_argument("--lot", action="store_true", help="code is a lot, not a heat")
    capability = lab_sub.add_parser(
        "capability", help="chemistry capability by alloy element"
    )
    capability.add_argument("--alloy")
    return {"lab": _lab}


def _elements(items: list[str]) -> dict[str, int]:
    return parse_int_assignments(items, "element ppm", "an integer")


def _lab(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.lab_command == "reading-add":
        result = lab.record_reading(
            store,
            config.actor,
            args.code,
            args.heat,
            args.kind,
            _elements(args.elements),
            taken_at=args.taken_at,
            notes=args.notes,
        )
        return result, 0 if result["comparison"]["passed"] else 1
    if args.lab_command == "reading-list":
        return ok({"readings": lab.list_readings(store, args.heat, args.kind)})
    if args.lab_command in ("correction-plan", "correction-record"):
        target = parse_bp(args.target) if args.target else None
        if args.lab_command == "correction-plan":
            return ok(
                lab.plan_correction(
                    store,
                    args.heat,
                    args.element,
                    parse_bp(args.grade),
                    parse_bp(args.recovery),
                    target,
                )
            )
        return ok(
            lab.record_correction(
                store,
                config.actor,
                args.code,
                args.heat,
                args.element,
                grade_bp=parse_bp(args.grade),
                recovery_bp=parse_bp(args.recovery),
                target_bp=target,
            )
        )
    if args.lab_command == "decide":
        return ok(
            lab.decide_heat(store, config.actor, args.code, args.heat, args.decision, args.reason)
        )
    if args.lab_command == "status":
        status = lab.heat_lab_status(store, args.heat)
        return status, 1 if status["pour_blocked"] else 0
    if args.lab_command == "capability":
        result = chemistry_capability.chemistry_capability(store, args.alloy)
        return result, 1 if result["incapable"] else 0
    if args.lot:
        return ok(lab.lot_certificate(store, args.code))
    return ok(lab.certificate_of_analysis(store, args.code))
