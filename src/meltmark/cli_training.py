"""Training commands: courses, records, competency requirements,
matrix and plan. Scores are percent, stored as basis points."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, training, units
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_GROUP = "training"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    tr = group_subparsers(sub, _GROUP, "training and competency", "training_command")
    add_command(tr, "course-add", "create a training course", ("--code", _REQ),
                ("--title", _REQ),
                ("--skill", {"required": True, "choices": specs.SKILLS}),
                ("--validity-days", {"required": True, "type": int}),
                ("--provider", _EMPTY))  # fmt: skip
    add_command(tr, "course-list", "list training courses",
                ("--skill", {"choices": specs.SKILLS}),
                ("--status", {"choices": specs.COURSE_STATUSES}))  # fmt: skip
    add_command(tr, "course-set-status", "retire or reactivate a course", "code",
                ("status", {"choices": specs.COURSE_STATUSES}))  # fmt: skip
    add_command(tr, "record", "record an employee completing a course", ("--code", _REQ),
                ("--employee", _REQ), ("--course", _REQ), "--completed-on",
                ("--result", {"default": "pass", "choices": specs.TRAINING_RESULTS}),
                "--score", ("--trainer", _EMPTY))  # fmt: skip
    add_command(tr, "require", "require a course for an operation", ("--code", _REQ),
                ("--operation", {"required": True, "choices": specs.OPERATIONS}),
                ("--course", _REQ))  # fmt: skip
    add_command(tr, "requirements", "list competency requirements",
                ("--operation", {"choices": specs.OPERATIONS}))  # fmt: skip
    add_command(tr, "status", "one employee against an operation", "employee",
                ("operation", {"choices": specs.OPERATIONS}), "--as-of")  # fmt: skip
    add_command(tr, "matrix", "competency matrix for all employees", "--as-of")
    add_command(tr, "plan", "training due within the horizon", "--as-of",
                ("--horizon-days", {"type": int, "default": 90}))  # fmt: skip
    return {_GROUP: _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.training_command](store, config, args)


_ACTIONS: dict[str, Action] = {
    "course-add": lambda s, c, a: ok(
        training.create_course(s, c.actor, a.code, a.title, a.skill, a.validity_days, a.provider)
    ),
    "course-list": lambda s, c, a: ok({"courses": training.list_courses(s, a.skill, a.status)}),
    "course-set-status": lambda s, c, a: ok(
        training.set_course_status(s, c.actor, a.code, a.status)
    ),
    "record": lambda s, c, a: ok(
        training.record_training(
            s,
            c.actor,
            a.code,
            a.employee,
            a.course,
            completed_on=a.completed_on,
            result=a.result,
            score_bp=units.parse_bp(a.score) if a.score else None,
            trainer=a.trainer,
        )
    ),
    "require": lambda s, c, a: ok(
        training.require_course_for_operation(s, c.actor, a.code, a.operation, a.course)
    ),
    "requirements": lambda s, c, a: ok(
        {"requirements": training.list_requirements(s, a.operation)}
    ),
    "status": lambda s, c, a: ok(training.competency_status(s, a.employee, a.operation, a.as_of)),
    "matrix": lambda s, c, a: ok(training.competency_matrix(s, a.as_of)),
    "plan": lambda s, c, a: ok(training.training_plan(s, a.as_of, a.horizon_days)),
}
