"""Shared CLI plumbing: the handler signature every command group returns
from its register function, and KEY=VALUE argument parsing. Config and
Store are re-exported here because every command module annotates its
handlers with them; one import home keeps module headers short."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import Any, TypeAlias

from meltmark.config import Config as Config
from meltmark.errors import ValidationError
from meltmark.store import Store as Store

# A handler returns (payload, exit_code); main renders and exits with it.
Handler = Callable[[Store, Config, argparse.Namespace], tuple[Any, int]]
# One leaf command's action in a dispatch table; same shape as Handler.
Action = Handler
Actions = dict[str, Action]
Handlers = dict[str, Handler]
SubParsers: TypeAlias = "argparse._SubParsersAction[argparse.ArgumentParser]"
# Argument option shorthands for declarative command tables.
REQUIRED: dict[str, Any] = {"required": True}
EMPTY_DEFAULT: dict[str, Any] = {"default": ""}
REQUIRED_INT: dict[str, Any] = {"required": True, "type": int}
# Whole argument declarations repeated across command groups.
CODE_ARG: Command = ("--code", REQUIRED)
NAME_ARG: Command = ("--name", REQUIRED)
NOTES_ARG: Command = ("--notes", EMPTY_DEFAULT)
QUANTITY_ARG: Command = ("--quantity", REQUIRED_INT)
COST_CENTS_ARG: Command = ("--cost-cents", {"type": int, "default": 0})


def ok(payload: Any) -> tuple[Any, int]:
    """Successful handler result: payload with exit code 0."""
    return payload, 0


def show_action(getter: Callable[[Store, str], Any]) -> Action:
    """The show-one-record action every register group declares:
    fetch by the positional code argument, exit 0."""
    return lambda s, c, a: ok(getter(s, a.code))


def list_action(key: str, lister: Callable[..., Any], *arg_names: str) -> Action:
    """The list action: rows under one payload key, filtered by
    the named namespace arguments in declaration order."""
    return lambda s, c, a: ok({key: lister(s, *(getattr(a, name) for name in arg_names))})


def status_action(setter: Callable[[Store, str | None, str, str], Any]) -> Action:
    """The status-move action: actor, code and target status."""
    return lambda s, c, a: ok(setter(s, c.actor, a.code, a.status))


def report_action(report: Callable[[Store], dict[str, Any]], *bad_keys: str) -> Action:
    """The report action: exit 1 when any named report list is
    non-empty (the negative answer), else exit 0."""

    def run(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
        payload = report(s)
        return payload, 1 if any(payload[key] for key in bad_keys) else 0

    return run


def group_subparsers(
    sub: argparse._SubParsersAction[argparse.ArgumentParser],
    name: str,
    help_text: str,
    dest: str,
) -> argparse._SubParsersAction[argparse.ArgumentParser]:
    """Create one command group and its required subcommand parser."""
    group = sub.add_parser(name, help=help_text)
    return group.add_subparsers(dest=dest, required=True)


def add_command(
    sub: argparse._SubParsersAction[argparse.ArgumentParser],
    name: str,
    help_text: str,
    *arguments: str | tuple[str, dict[str, Any]],
) -> argparse.ArgumentParser:
    """Declare one leaf command and its arguments in a single call:
    a bare string is a plain argument, a (name, options) pair carries
    argparse options. Keeps command tables declarative."""
    parser = sub.add_parser(name, help=help_text)
    for argument in arguments:
        if isinstance(argument, str):
            parser.add_argument(argument)
        else:
            parser.add_argument(argument[0], **argument[1])
    return parser


Command = tuple[Any, ...]
Register = Callable[["argparse._SubParsersAction[argparse.ArgumentParser]"], dict[str, Handler]]


def group_register(
    group: str,
    help_text: str,
    dest: str,
    commands: tuple[Command, ...],
    actions: dict[str, Action],
) -> Register:
    """Build a group's register function from its declarative command
    table and action table, so each cli module states only what is
    specific to its group."""

    def register(
        sub: argparse._SubParsersAction[argparse.ArgumentParser],
    ) -> dict[str, Handler]:
        grp = group_subparsers(sub, group, help_text, dest)
        for command in commands:
            add_command(grp, *command)
        return {group: dispatcher(actions, dest)}

    return register


class Group:
    """One declarative command group: leaf commands and their
    actions are added together, so a cli module imports this
    class and its argument shorthands instead of the whole
    factory set. The standard register shapes (list, show,
    status, report) are methods; anything else passes its
    own action."""

    def __init__(self, name: str, help_text: str) -> None:
        self.name = name
        self.help_text = help_text
        self._commands: list[Command] = []
        self._actions: dict[str, Action] = {}

    def add(
        self,
        name: str,
        help_text: str,
        *arguments: str | tuple[str, dict[str, Any]],
        action: Action,
    ) -> None:
        if name in self._actions:
            raise ValidationError(f"command {name!r} declared twice in group {self.name!r}")
        self._commands.append((name, help_text, *arguments))
        self._actions[name] = action

    def listing(
        self,
        name: str,
        help_text: str,
        key: str,
        lister: Callable[..., Any],
        *arguments: str | tuple[str, dict[str, Any]],
        filters: tuple[str, ...] = (),
    ) -> None:
        self.add(name, help_text, *arguments, action=list_action(key, lister, *filters))

    def showing(self, name: str, help_text: str, getter: Callable[[Store, str], Any]) -> None:
        self.add(name, help_text, "code", action=show_action(getter))

    def status(
        self,
        name: str,
        help_text: str,
        setter: Callable[[Store, str | None, str, str], Any],
        statuses: tuple[str, ...],
    ) -> None:
        self.add(
            name,
            help_text,
            "code",
            ("--status", {"required": True, "choices": statuses}),
            action=status_action(setter),
        )

    def reporting(
        self,
        name: str,
        help_text: str,
        report: Callable[[Store], dict[str, Any]],
        *bad_keys: str,
    ) -> None:
        self.add(name, help_text, action=report_action(report, *bad_keys))

    def calling(
        self,
        name: str,
        help_text: str,
        fn: Callable[..., Any],
        *arguments: str | tuple[str, dict[str, Any]],
        fields: tuple[str, ...] = (),
        kwargs: tuple[str, ...] = (),
        optional: tuple[str, ...] = (),
        bad_field: str = "",
        bad_values: tuple[str, ...] = (),
        bad_result: tuple[str, ...] = (),
        renames: dict[str, str] | None = None,
        negated: dict[str, str] | None = None,
    ) -> None:
        """A leaf command calling one domain function with the
        store, actor and the named namespace fields in order;
        kwargs pass by name, optional ones as None when empty.
        Exit 1 when bad_field holds one of bad_values, or when
        the payload value at the bad_result key path does.
        Renames map a namespace field to the parameter it feeds."""

        def action(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
            named = {key: getattr(a, key) for key in kwargs}
            named.update({key: getattr(a, key) or None for key in optional})
            named.update({param: getattr(a, key) for key, param in (renames or {}).items()})
            named.update({param: not getattr(a, key) for key, param in (negated or {}).items()})
            payload = fn(s, c.actor, *(getattr(a, key) for key in fields), **named)
            bad = bool(bad_field) and getattr(a, bad_field) in bad_values
            if bad_result:
                value: Any = payload
                for key in bad_result:
                    value = value[key]
                bad = bad or value in bad_values
            return payload, 1 if bad else 0

        self.add(name, help_text, *arguments, action=action)

    def register(
        self, sub: argparse._SubParsersAction[argparse.ArgumentParser]
    ) -> dict[str, Handler]:
        dest = f"{self.name.replace('-', '_')}_command"
        return group_register(
            self.name, self.help_text, dest, tuple(self._commands), self._actions
        )(sub)


def group_builder(
    group: str,
    help_text: str,
    dest: str,
    build: Callable[[argparse._SubParsersAction[argparse.ArgumentParser]], None],
    actions: dict[str, Action],
) -> Register:
    """Register factory for groups whose command declarations are
    written as add_command calls in a build function rather than a
    table; the group wiring itself stays in one place."""

    def register(
        sub: argparse._SubParsersAction[argparse.ArgumentParser],
    ) -> dict[str, Handler]:
        build(group_subparsers(sub, group, help_text, dest))
        return {group: dispatcher(actions, dest)}

    return register


def dispatcher(actions: dict[str, Action], dest: str) -> Handler:
    """The handler for one declarative group: look the leaf command up in
    the group's action table by its argparse dest and run it. Groups
    declare commands and actions; this owns the repeated lookup."""

    def dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
        return actions[getattr(args, dest)](store, config, args)

    return dispatch


def parse_assignments(items: list[str], what: str) -> dict[str, str]:
    """Parse KEY=VALUE arguments, refusing malformed entries and duplicates
    instead of silently letting a later value overwrite an earlier one."""
    parsed: dict[str, str] = {}
    for item in items:
        key, sep, value = item.partition("=")
        if not sep or not key.strip() or not value.strip():
            raise ValidationError(f"{what} entry must be KEY=VALUE, got {item!r}")
        key = key.strip()
        if key in parsed:
            raise ValidationError(f"{what} entry {key!r} given twice")
        parsed[key] = value.strip()
    return parsed


def parse_int_assignments(items: list[str], what: str, unit: str) -> dict[str, int]:
    """Parse KEY=VALUE arguments where every value must be an integer."""
    parsed: dict[str, int] = {}
    for name, value in parse_assignments(items, what).items():
        try:
            parsed[name] = int(value)
        except ValueError:
            raise ValidationError(f"{what} for {name} must be {unit}, got {value!r}") from None
    return parsed


def parse_bp_assignments(items: list[str], what: str) -> dict[str, int]:
    """Parse KEY=BP arguments where every value is basis points."""
    return parse_int_assignments(items, what, "basis points")
