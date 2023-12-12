import argparse
from pathlib import Path

from meltmark.cli import build_parser

ROOT = Path(__file__).resolve().parent.parent


def leaf_commands(parser: argparse.ArgumentParser, prefix: str = "") -> list[str]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            leaves: list[str] = []
            for name, sub in action.choices.items():
                leaves.extend(leaf_commands(sub, f"{prefix} {name}".strip()))
            return leaves
    return [prefix]


def test_command_reference_covers_every_leaf() -> None:
    leaves = leaf_commands(build_parser())
    reference = (ROOT / "docs" / "commands.md").read_text()
    assert f"## Commands ({len(leaves)})" in reference
    readme = (ROOT / "README.md").read_text()
    assert f"({len(leaves)} commands)" in readme
    for leaf in leaves:
        assert f"`{leaf}" in reference, f"docs/commands.md is missing {leaf!r}"


def test_readme_examples_are_real_commands() -> None:
    readme = (ROOT / "README.md").read_text()
    leaves = leaf_commands(build_parser())
    for line in readme.splitlines():
        if line.startswith("$ meltmark"):
            words = line.split()
            # Skip global options and their values to reach the command words.
            rest = words[2:]
            while rest and rest[0].startswith("--"):
                rest = rest[2:] if rest[0] in ("--db", "--actor") else rest[1:]
            assert any(" ".join(rest[: len(leaf.split())]) == leaf for leaf in leaves), line
