"""Customer-scorecard commands. Scores and weights are percent on
the command line, basis points in storage."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import scorecards, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp

_GROUP = "scorecard"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "customer scorecards", "scorecard_command")
    add_command(grp, "create", "create a monthly scorecard", ("--code", _REQ),
                ("--customer", _REQ), ("--period", _REQ))  # fmt: skip
    add_command(grp, "metric-set", "score one metric on a card", ("--code", _REQ),
                ("--card", _REQ),
                ("--metric", {"required": True, "choices": specs.SCORECARD_METRICS}),
                ("--score-pct", _REQ), ("--weight-pct", _REQ),
                ("--note", _EMPTY))  # fmt: skip
    add_command(grp, "publish", "publish a complete scorecard", "code", "--published-on")
    add_command(grp, "show", "show a scorecard with grade", "code")
    add_command(grp, "list", "list scorecards", "--customer",
                ("--status", {"choices": specs.SCORECARD_STATUSES}))  # fmt: skip
    add_command(grp, "action-add", "add an improvement action", ("--code", _REQ),
                ("--card", _REQ), ("--description", _REQ),
                ("--owner", _EMPTY), "--due")  # fmt: skip
    add_command(grp, "action-close", "close an improvement action", "code",
                ("status", {"choices": specs.SCORECARD_ACTION_STATUSES}),
                ("--evidence", _EMPTY))  # fmt: skip
    add_command(grp, "trend", "published score trend for a customer", "customer")
    add_command(grp, "report", "latest grades and overdue actions", "--as-of")
    return {_GROUP: dispatcher(_ACTIONS, "scorecard_command")}


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = scorecards.scorecard_report(s, a.as_of)
    return report, 1 if report["overdue_actions"] else 0


_ACTIONS: dict[str, Action] = {
    "create": lambda s, c, a: ok(
        scorecards.create_scorecard(s, c.actor, a.code, a.customer, a.period)
    ),
    "metric-set": lambda s, c, a: ok(
        scorecards.set_metric(
            s,
            c.actor,
            a.code,
            a.card,
            a.metric,
            parse_bp(a.score_pct),
            parse_bp(a.weight_pct),
            a.note,
        )
    ),
    "publish": lambda s, c, a: ok(scorecards.publish_scorecard(s, c.actor, a.code, a.published_on)),
    "show": lambda s, c, a: ok(scorecards.get_scorecard(s, a.code)),
    "list": lambda s, c, a: ok({"scorecards": scorecards.list_scorecards(s, a.customer, a.status)}),
    "action-add": lambda s, c, a: ok(
        scorecards.add_action(s, c.actor, a.code, a.card, a.description, a.owner, a.due)
    ),
    "action-close": lambda s, c, a: ok(
        scorecards.close_action(s, c.actor, a.code, a.status, a.evidence)
    ),
    "trend": lambda s, c, a: ok(scorecards.customer_trend(s, a.customer)),
    "report": _report,
}
