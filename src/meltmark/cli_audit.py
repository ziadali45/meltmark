"""Data-quality audit commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import data_quality
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    group = sub.add_parser("quality", help="cross-entity data-quality audit")
    gsub = group.add_subparsers(dest="quality_command", required=True)
    run = gsub.add_parser("run", help="run consistency checks; exit 1 on errors")
    run.add_argument("--severity", choices=("error", "warning", "info"))
    gsub.add_parser("checks", help="list the checks the audit runs")
    return {"quality": _audit}


def _audit(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.quality_command == "checks":
        return {"checks": data_quality.check_names()}, 0
    result = data_quality.audit(store, severity=args.severity)
    return result, 1 if result["by_severity"].get("error") else 0
