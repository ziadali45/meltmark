# Contributing

## Setup

```console
pip install -e .
```

## Gates

Every change keeps all of these green:

```console
ruff check .
ruff format --check .
mypy
uv run python scripts/check_duplication.py
pytest --cov=meltmark --cov-fail-under=94
pip-audit
```

## Conventions

- One logical change per commit, conventional-commit prefix, tests included.
- Domain rules live in the domain modules; the CLI parses and formats only.
- Money is integer USD cents, mass integer grams, percentages basis points.
  Parse exactly and refuse what would need rounding.
- Invalid input fails loudly with a typed error and the documented exit
  code. Never clamp, default, or skip silently.
- Migrations are append-only: add the next number, never edit a shipped one.
- Every mutation takes an actor and writes an audit row in the same
  transaction.
- Docs must match the code; `docs/commands.md` is pinned to the parser by
  a test.
- Duplication ceilings in `scripts/check_duplication.py` ratchet down only.
