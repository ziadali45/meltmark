"""Crew commands: employees, skills, shifts, rosters, labour bookings.
Rates are USD per minute; shift times are HH:MM."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import crew, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_cents


def _minute_of_day(text: str) -> int:
    parts = text.strip().split(":")
    if len(parts) != 2:
        raise ValidationError(f"shift time must be HH:MM, got {text!r}")
    try:
        hour, minute = int(parts[0]), int(parts[1])
    except ValueError as exc:
        raise ValidationError(f"shift time must be HH:MM, got {text!r}") from exc
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValidationError(f"shift time must be within a day, got {text!r}")
    return hour * 60 + minute


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    emp = group_subparsers(sub, "employee", "employees and certified skills", "employee_command")
    add_command(emp, "add", "add an employee (rate per minute)", ("--code", _REQ),
                ("--name", _REQ),
                ("--role", {"required": True, "choices": specs.EMPLOYEE_ROLES}),
                ("--rate-per-minute", _REQ), "--hired-on")  # fmt: skip
    add_command(emp, "show", "show one employee with skills", "code")
    add_command(emp, "list", "list employees",
                ("--role", {"choices": specs.EMPLOYEE_ROLES}),
                ("--status", {"choices": specs.EMPLOYEE_STATUSES}))  # fmt: skip
    add_command(emp, "set-status", "activate or deactivate an employee", "code",
                ("status", {"choices": specs.EMPLOYEE_STATUSES}))  # fmt: skip
    add_command(emp, "certify", "grant or renew a certified skill", "code",
                ("--skill", {"required": True, "choices": specs.SKILLS}),
                ("--level", {"type": int, "default": 1}), "--until")  # fmt: skip
    shift_sub = group_subparsers(sub, "shift", "shifts and rosters", "shift_command")
    add_command(shift_sub, "add", "add a shift (HH:MM, may wrap midnight)",
                ("--code", _REQ), ("--name", _REQ), ("--start", _REQ), ("--end", _REQ))  # fmt: skip
    add_command(shift_sub, "list", "list shifts")
    add_command(shift_sub, "roster", "roster an employee on a shift for a date",
                ("--code", _REQ), ("--employee", _REQ), ("--shift", _REQ),
                ("--date", _REQ))  # fmt: skip
    add_command(shift_sub, "roster-list", "list roster entries", "--date", "--employee")
    lab = group_subparsers(sub, "labour", "labour bookings and cost", "labour_command")
    add_command(lab, "book", "book minutes against a heat/order/work order/route step",
                ("--code", _REQ), ("--employee", _REQ),
                ("--target-kind", {"required": True, "choices": specs.LABOUR_TARGETS}),
                ("--target", _REQ), ("--minutes", {"required": True, "type": int}),
                ("--date", _REQ), ("--step", _EMPTY))  # fmt: skip
    add_command(lab, "list", "list labour bookings", "--employee",
                ("--target-kind", {"choices": specs.LABOUR_TARGETS}), "--date")  # fmt: skip
    add_command(lab, "order-cost", "labour cost booked to an order", "order")
    add_command(lab, "report", "labour by employee and target over a range",
                ("--from", {"dest": "start_date"}), ("--to", {"dest": "end_date"}))  # fmt: skip
    return {"employee": _employee, "shift": _shift, "labour": _labour}


def _employee(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _EMPLOYEE_ACTIONS[args.employee_command](store, config, args)


def _shift(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _SHIFT_ACTIONS[args.shift_command](store, config, args)


def _labour(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _LABOUR_ACTIONS[args.labour_command](store, config, args)


_EMPLOYEE_ACTIONS: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        crew.create_employee(
            s, c.actor, a.code, a.name, a.role, parse_cents(a.rate_per_minute), hired_on=a.hired_on
        )
    ),
    "show": lambda s, c, a: ok(crew.get_employee(s, a.code)),
    "list": lambda s, c, a: ok({"employees": crew.list_employees(s, a.role, a.status)}),
    "set-status": lambda s, c, a: ok(crew.set_employee_status(s, c.actor, a.code, a.status)),
    "certify": lambda s, c, a: ok(
        crew.certify_skill(s, c.actor, a.code, a.skill, a.level, a.until)
    ),
}
_SHIFT_ACTIONS: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        crew.create_shift(
            s, c.actor, a.code, a.name, _minute_of_day(a.start), _minute_of_day(a.end)
        )
    ),
    "list": lambda s, c, a: ok({"shifts": crew.list_shifts(s)}),
    "roster": lambda s, c, a: ok(
        crew.roster_employee(s, c.actor, a.code, a.employee, a.shift, a.date)
    ),
    "roster-list": lambda s, c, a: ok({"roster": crew.list_roster(s, a.date, a.employee)}),
}
_LABOUR_ACTIONS: dict[str, Action] = {
    "book": lambda s, c, a: ok(
        crew.book_labour(
            s, c.actor, a.code, a.employee, a.target_kind, a.target, a.minutes, a.date, step=a.step
        )
    ),
    "list": lambda s, c, a: ok(
        {"bookings": crew.list_bookings(s, a.employee, a.target_kind, a.date)}
    ),
    "order-cost": lambda s, c, a: ok(crew.labour_cost_for_order(s, a.order)),
    "report": lambda s, c, a: ok(crew.labour_report(s, a.start_date, a.end_date)),
}
