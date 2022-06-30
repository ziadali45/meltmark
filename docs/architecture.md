# Architecture

Meltmark is a single-process Python CLI over one SQLite database. There is
no server and no runtime dependency beyond the standard library.

## Layers

1. **Declarations** (`specs.py`) — closed vocabularies, element symbols, and
   the order/heat transition tables. One home per piece of knowledge.
2. **Store** (`store.py`) — SQLite connection, append-only contiguity-checked
   migrations, the one transaction boundary (`BEGIN IMMEDIATE`; nested calls
   join the outer transaction), savepoints for import rows, and the audit
   writer. Values are always bound parameters; IN-lists are bound as one
   JSON parameter through `json_each`.
3. **Domain** (`alloys.py`, `customers.py`, `tooling.py`, `furnaces.py`,
   `orders.py`, `heats.py`, `reports.py`, `transfer.py`, `backup.py`,
   `audit.py`) — validation and cross-entity rules. Check-then-write rules
   re-read inside the transaction. Every mutation requires a non-blank
   actor and writes an audit row in the same transaction.
4. **CLI** (`cli.py`, `render.py`) — parse, call the domain, format. The CLI
   computes nothing domain-shaped; renderers only format.

Configuration is injected (`config.py`): the domain never reads the
environment.

## Quantities

Money is USD integer cents, parsed with `Decimal` and refusing fractional
cents. Mass is integer grams. Chemistry and recipe percentages are integer
basis points. Charge cost is exact: a sub-cent remainder is reported, never
rounded away. Yield and melt loss are derived from recorded masses, never
stored.

## Errors and exit codes

Typed errors carry stable codes (`validation`, `not_found`, `conflict`,
`invalid_transition`, `partial`, `store`) and the exit code the CLI must
use: `0` answered, `1` negative or partial answer, `2` unusable input or
environment. Invalid input fails loudly; nothing is clamped, defaulted, or
skipped silently. A partial import reports every rejected row and exits 1.

## Data and egress

All data stays in the local database file (created `0600`, as are backups).
The only outputs are stdout, an export bundle or backup the operator
explicitly asks for, and nothing is sent over a network. There are no
secrets to configure; the actor is attribution for the audit trail, not
authentication (see `SECURITY.md`).
