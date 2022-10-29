"""Crew commands: employees, skills, shifts, rosters, labour bookings.
Rates are USD per minute; shift times are HH:MM."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import crew, specs
from meltmark.cli_common import Handler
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
    employee = sub.add_parser("employee", help="employees and certified skills")
    emp = employee.add_subparsers(dest="employee_command", required=True)
    add = emp.add_parser("add", help="add an employee (rate per minute)")
    add.add_argument("--code", required=True)
    add.add_argument("--name", required=True)
    add.add_argument("--role", required=True, choices=specs.EMPLOYEE_ROLES)
    add.add_argument("--rate-per-minute", required=True)
    add.add_argument("--hired-on")
    emp.add_parser("show", help="show one employee with skills").add_argument("code")
    listing = emp.add_parser("list", help="list employees")
    listing.add_argument("--role", choices=specs.EMPLOYEE_ROLES)
    listing.add_argument("--status", choices=specs.EMPLOYEE_STATUSES)
    status = emp.add_parser("set-status", help="activate or deactivate an employee")
    status.add_argument("code")
    status.add_argument("status", choices=specs.EMPLOYEE_STATUSES)
    certify = emp.add_parser("certify", help="grant or renew a certified skill")
    certify.add_argument("code")
    certify.add_argument("--skill", required=True, choices=specs.SKILLS)
    certify.add_argument("--level", type=int, default=1)
    certify.add_argument("--until")

    shift = sub.add_parser("shift", help="shifts and rosters")
    shift_sub = shift.add_subparsers(dest="shift_command", required=True)
    sadd = shift_sub.add_parser("add", help="add a shift (HH:MM, may wrap midnight)")
    sadd.add_argument("--code", required=True)
    sadd.add_argument("--name", required=True)
    sadd.add_argument("--start", required=True)
    sadd.add_argument("--end", required=True)
    shift_sub.add_parser("list", help="list shifts")
    roster = shift_sub.add_parser("roster", help="roster an employee on a shift for a date")
    roster.add_argument("--code", required=True)
    roster.add_argument("--employee", required=True)
    roster.add_argument("--shift", required=True)
    roster.add_argument("--date", required=True)
    roster_list = shift_sub.add_parser("roster-list", help="list roster entries")
    roster_list.add_argument("--date")
    roster_list.add_argument("--employee")

    labour = sub.add_parser("labour", help="labour bookings and cost")
    lab = labour.add_subparsers(dest="labour_command", required=True)
    book = lab.add_parser("book", help="book minutes against a heat/order/work order/route step")
    book.add_argument("--code", required=True)
    book.add_argument("--employee", required=True)
    book.add_argument("--target-kind", required=True, choices=specs.LABOUR_TARGETS)
    book.add_argument("--target", required=True)
    book.add_argument("--minutes", required=True, type=int)
    book.add_argument("--date", required=True)
    book.add_argument("--step", default="")
    bookings = lab.add_parser("list", help="list labour bookings")
    bookings.add_argument("--employee")
    bookings.add_argument("--target-kind", choices=specs.LABOUR_TARGETS)
    bookings.add_argument("--date")
    lab.add_parser("order-cost", help="labour cost booked to an order").add_argument("order")
    report = lab.add_parser("report", help="labour by employee and target over a range")
    report.add_argument("--from", dest="start_date")
    report.add_argument("--to", dest="end_date")
    return {"employee": _employee, "shift": _shift, "labour": _labour}


def _employee(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.employee_command == "add":
        return (
            crew.create_employee(
                store,
                config.actor,
                args.code,
                args.name,
                args.role,
                parse_cents(args.rate_per_minute),
                hired_on=args.hired_on,
            ),
            0,
        )
    if args.employee_command == "show":
        return crew.get_employee(store, args.code), 0
    if args.employee_command == "list":
        return {"employees": crew.list_employees(store, args.role, args.status)}, 0
    if args.employee_command == "set-status":
        return crew.set_employee_status(store, config.actor, args.code, args.status), 0
    return (
        crew.certify_skill(store, config.actor, args.code, args.skill, args.level, args.until),
        0,
    )


def _shift(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.shift_command == "add":
        return (
            crew.create_shift(
                store,
                config.actor,
                args.code,
                args.name,
                _minute_of_day(args.start),
                _minute_of_day(args.end),
            ),
            0,
        )
    if args.shift_command == "list":
        return {"shifts": crew.list_shifts(store)}, 0
    if args.shift_command == "roster":
        return (
            crew.roster_employee(
                store, config.actor, args.code, args.employee, args.shift, args.date
            ),
            0,
        )
    return {"roster": crew.list_roster(store, args.date, args.employee)}, 0


def _labour(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.labour_command == "book":
        return (
            crew.book_labour(
                store,
                config.actor,
                args.code,
                args.employee,
                args.target_kind,
                args.target,
                args.minutes,
                args.date,
                step=args.step,
            ),
            0,
        )
    if args.labour_command == "list":
        return {
            "bookings": crew.list_bookings(store, args.employee, args.target_kind, args.date)
        }, 0
    if args.labour_command == "order-cost":
        return crew.labour_cost_for_order(store, args.order), 0
    return crew.labour_report(store, args.start_date, args.end_date), 0
