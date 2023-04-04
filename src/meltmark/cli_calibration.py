"""Calibration commands: instruments, as-found/as-left records,
impact review and the due report. Values are decimal units parsed
to exact milli-units."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import calibration, specs, units
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    cal = group_subparsers(sub, "calibration", "instrument calibration", "calibration_command")
    add_command(cal, "instrument-add", "register an instrument", ("--code", _REQ),
                ("--name", _REQ),
                ("--kind", {"required": True, "choices": specs.INSTRUMENT_KINDS}),
                ("--tolerance", _REQ),
                ("--interval-days", {"required": True, "type": int}),
                ("--unit", _EMPTY), ("--serial", _EMPTY), ("--location", _EMPTY),
                "--last-calibrated-on")  # fmt: skip
    add_command(cal, "instrument-list", "list instruments with due states",
                ("--kind", {"choices": specs.INSTRUMENT_KINDS}),
                ("--status", {"choices": specs.INSTRUMENT_STATUSES}), "--as-of")  # fmt: skip
    add_command(cal, "instrument-show", "show one instrument", "code", "--as-of")
    add_command(cal, "instrument-set-status", "quarantine, reactivate or retire", "code",
                ("status", {"choices": specs.INSTRUMENT_STATUSES}))  # fmt: skip
    add_command(cal, "record", "record a calibration as-found/as-left", ("--code", _REQ),
                ("--instrument", _REQ), ("--reference", _REQ), ("--as-found", _REQ),
                "--as-left", "--calibrated-on", ("--provider", _EMPTY),
                ("--certificate", _EMPTY), ("--notes", _EMPTY))  # fmt: skip
    add_command(cal, "history", "calibration history for an instrument", "code")
    add_command(cal, "impact", "records suspect since last good calibration", "code")
    add_command(cal, "report", "calibration due report", "--as-of")
    return {"calibration": _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.calibration_command](store, config, args)


def _record(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    result = calibration.record_calibration(
        store, config.actor, args.code, args.instrument,
        units.parse_milli(args.reference, "reference"),
        units.parse_milli(args.as_found, "as-found"),
        units.parse_milli(args.as_left, "as-left") if args.as_left else None,
        calibrated_on=args.calibrated_on, provider=args.provider,
        certificate=args.certificate, notes=args.notes,
    )  # fmt: skip
    return result, 1 if result["verdict"] == "fail" else 0


_ACTIONS: dict[str, Action] = {
    "instrument-add": lambda s, c, a: ok(
        calibration.register_instrument(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            units.parse_milli(a.tolerance, "tolerance"),
            a.interval_days,
            unit=a.unit,
            serial=a.serial,
            location=a.location,
            last_calibrated_on=a.last_calibrated_on,
        )
    ),
    "instrument-list": lambda s, c, a: ok(
        {"instruments": calibration.list_instruments(s, a.kind, a.status, a.as_of)}
    ),
    "instrument-show": lambda s, c, a: ok(calibration.get_instrument(s, a.code, a.as_of)),
    "instrument-set-status": lambda s, c, a: ok(
        calibration.set_instrument_status(s, c.actor, a.code, a.status)
    ),
    "record": _record,
    "history": lambda s, c, a: ok({"calibrations": calibration.calibration_history(s, a.code)}),
    "impact": lambda s, c, a: ok(calibration.impact_report(s, a.code)),
    "report": lambda s, c, a: ok(calibration.calibration_report(s, a.as_of)),
}
