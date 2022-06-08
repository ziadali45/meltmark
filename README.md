# Meltmark

Metal casting foundry operations from the command line: alloys with chemistry
specifications, patterns and core boxes, furnaces, heats with charge
composition and yield arithmetic, and casting orders with a guarded state
machine. Data lives in a single SQLite database; every mutation is audited
with a required actor.

Requires Python 3.10 or newer. No runtime dependencies.

## Quick start

```console
$ meltmark --db foundry.db init
$ meltmark --db foundry.db --actor sam alloy add --code GJL250 --name "Grey iron 250" --family iron
$ meltmark --db foundry.db --json alloy list
```

See `docs/commands.md` for the full command reference and
`docs/architecture.md` for the design. Money is USD integer cents; mass is
integer grams; chemistry percentages are basis points (1 bp = 0.01%).

## Exit codes

- `0` — answered
- `1` — negative or partial answer (for example a chemistry check that fails,
  or an import where some rows were rejected)
- `2` — unusable input or environment

## Development

```console
$ uv sync --locked
$ uv run pytest
$ uv run ruff check . && uv run ruff format --check .
$ uv run mypy
```
