"""Thin CLI: parse, call the domain, format. Exit codes: 0 answered,
1 negative/partial answer, 2 unusable input or environment. Command groups
register their own parsers and handlers; this module only assembles them."""

import argparse
import sys
from pathlib import Path

from meltmark import (
    __version__,
    backup,
    cli_inspection,
    cli_lots,
    cli_molding,
    cli_orders,
    cli_pouring,
    cli_reference,
    cli_system,
    cli_treatment,
)
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.errors import MeltmarkError
from meltmark.render import render
from meltmark.store import Store

# Command groups in the order their help sections should appear.
_GROUPS = (
    cli_system,
    cli_reference,
    cli_orders,
    cli_molding,
    cli_pouring,
    cli_lots,
    cli_treatment,
    cli_inspection,
)
_HANDLERS: dict[str, Handler] = {}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="meltmark",
        description="Metal casting foundry operations: alloys, patterns, furnaces, "
        "heats, and casting orders.",
    )
    parser.add_argument("--db", default="meltmark.db", help="database path (default meltmark.db)")
    parser.add_argument("--actor", help="who is making the change; required for mutations")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument("--version", action="version", version=f"meltmark {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    for group in _GROUPS:
        _HANDLERS.update(group.register(sub))
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = Config(db_path=Path(args.db), actor=args.actor, json_output=args.json)
    try:
        if args.command == "restore":
            # Restore creates the destination; opening the store first would
            # create an empty database there and make restore refuse.
            payload, exit_code = backup.restore(Path(args.path), config.db_path), 0
        else:
            store = Store(config.db_path)
            try:
                payload, exit_code = _HANDLERS[args.command](store, config, args)
            finally:
                store.close()
    except MeltmarkError as exc:
        error = {"error": exc.message, "code": exc.code}
        print(render(error, config.json_output), file=sys.stderr)
        return exc.exit_code
    print(render(payload, config.json_output))
    return exit_code
