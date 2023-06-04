"""Quality-system commands: management review."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import quality_review
from meltmark.cli_common import Action, Handler, add_command, group_subparsers
from meltmark.config import Config
from meltmark.store import Store

_GROUP = "review"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "quality system review", "review_command")
    add_command(grp, "management", "management review signal roll-up", "--as-of")
    return {_GROUP: _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.review_command](store, config, args)


def _review(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    review = quality_review.management_review(store, args.as_of)
    return review, 1 if review["signal_total"] else 0


_ACTIONS: dict[str, Action] = {"management": _review}
