"""Shared CLI action factories: payload shape and exit codes
match the hand-written lambdas they replace."""

import argparse
from pathlib import Path
from typing import Any

import pytest

from meltmark import cli_common
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store


def _args(**values: Any) -> argparse.Namespace:
    return argparse.Namespace(**values)


def _config(actor: str | None = None) -> Config:
    return Config(db_path=Path("unused.db"), actor=actor)


def test_show_action_fetches_by_code(store: Store) -> None:
    action = cli_common.show_action(lambda s, code: {"code": code})
    assert action(store, _config(), _args(code="PB-1")) == ({"code": "PB-1"}, 0)


def test_list_action_passes_named_filters(store: Store) -> None:
    seen: list[Any] = []

    def lister(s: Store, status: str | None, kind: str | None) -> list[str]:
        seen.extend([status, kind])
        return ["row"]

    action = cli_common.list_action("rows", lister, "status", "kind")
    payload, code = action(store, _config(), _args(status="open", kind=None))
    assert (payload, code) == ({"rows": ["row"]}, 0)
    assert seen == ["open", None]


def test_status_action_passes_actor_code_status(store: Store) -> None:
    action = cli_common.status_action(
        lambda s, actor, code, status: {"actor": actor, "code": code, "status": status}
    )
    payload, code = action(store, _config("sam"), _args(code="PB-1", status="retired"))
    assert payload == {"actor": "sam", "code": "PB-1", "status": "retired"}
    assert code == 0


def test_report_action_exit_code_follows_bad_lists(store: Store) -> None:
    calm = cli_common.report_action(lambda s: {"failing": [], "watch": ["PB-1"]}, "failing")
    assert calm(store, _config(), _args())[1] == 0
    bad = cli_common.report_action(lambda s: {"failing": ["PB-1"]}, "failing")
    assert bad(store, _config(), _args())[1] == 1


def test_group_collects_commands_and_dispatches(store: Store) -> None:
    group = cli_common.Group("widgets", "widget commands")
    group.showing("show", "show one widget", lambda s, code: {"code": code})
    group.reporting("report", "widget report", lambda s: {"broken": []}, "broken")
    parser = argparse.ArgumentParser()
    handlers = group.register(parser.add_subparsers(dest="group", required=True))
    args = parser.parse_args(["widgets", "show", "W-1"])
    payload, code = handlers["widgets"](store, _config(), args)
    assert (payload, code) == ({"code": "W-1"}, 0)
    args = parser.parse_args(["widgets", "report"])
    assert handlers["widgets"](store, _config(), args)[1] == 0


def test_group_refuses_duplicate_command() -> None:
    group = cli_common.Group("widgets", "widget commands")
    group.showing("show", "show one widget", lambda s, code: {"code": code})
    with pytest.raises(ValidationError, match="declared twice"):
        group.showing("show", "show again", lambda s, code: {"code": code})


def test_shared_argument_declarations() -> None:
    name, options = cli_common.QUANTITY_ARG
    assert name == "--quantity"
    assert options == {"required": True, "type": int}
    assert cli_common.COST_CENTS_ARG[0] == "--cost-cents"
    assert cli_common.NOTES_ARG[0] == "--notes"
