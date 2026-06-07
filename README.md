# Meltmark

Metal casting foundry operations from the command line, from order to
inspected casting: alloys with chemistry and hardness specifications,
patterns and core boxes, furnaces, heats with charge composition, molds
and cores with exact gating/riser yield arithmetic, ladles and pours with
temperature-window validation and returns accounting, casting lots on a
finishing route with rework loops, heat-treatment cycles with overlap
detection and certificates, and inspection plans, judged results,
accept/reject decisions and nonconformance records. Charge-material lots
are stocked by supplier and certificate chemistry and drawn into heats
FIFO or by named lot; energy is metered per asset and costed per heat,
cycle and order; preventive maintenance plans and work orders track
breakdowns, relining and downtime. The commercial chain runs alongside:
rate cards and quotations with exact cost build-up, accept-to-order,
quote-versus-actual margin; suppliers, purchase orders and goods
receipts that create charge-material lots; shipments of QC-accepted
castings with fulfilment and backorder tracking; invoices with exact
tax, credit notes, payment allocation, ageing and customer statements.
A production calendar books heats, treatment cycles, pours and
maintenance windows with conflict detection and due-date risk, and
scrap/rework cost reports price recorded history by reason, alloy and
period. The whole chain — order -> heat -> pour -> mold -> lot ->
treatment/inspection/NCR — is queryable with `report trace`. Molding
sand batches carry declared property ranges and judged tests, and
out-of-spec sand blocks mold preparation; spectrometer readings in
exact ppm are compared with the alloy specification, correction
additions are calculated by mass balance, and a held or unreleased
heat cannot pour. Employees, skills, shifts and rosters support
labour booking with overtime and skill-gated sign-off for pouring,
heat treatment and inspection (attribution, not authentication).
Safety records cover incidents, permits with expiry alerts (an
expired, suspended or revoked furnace permit blocks melting),
emissions against limits and equipment inspections. Customer
returns are authorised against shipments, received, dispositioned
to rework, scrap, restock or a linked credit note, and reported as
return rates by customer and alloy. Data lives in a single SQLite
database; every mutation is audited with a required actor.

Requires Python 3.10 or newer. Runtime dependencies are structlog
(structured JSON logging on stderr), prometheus-client (the `metrics`
exposition) and sentry-sdk (optional error tracking, off unless
`MELTMARK_SENTRY_DSN` is set; see `SECURITY.md`).

## Quick start

```console
$ meltmark --db foundry.db init
$ meltmark --db foundry.db --actor sam alloy add --code GJL250 --name "Grey iron 250" --family iron
$ meltmark --db foundry.db --json alloy list
$ meltmark --db foundry.db health
```

Configuration can come from the environment (`MELTMARK_DB`,
`MELTMARK_ACTOR`, `MELTMARK_LOG_LEVEL`, `MELTMARK_SENTRY_DSN`; see
`.env.example`), and `--log-level INFO` turns on structured JSON logs on
stderr while stdout keeps carrying only the payload.

## A worked example

From an empty database to a planned heat for a confirmed order. Every
mutation names its actor; reads do not need one.

```console
$ meltmark --db foundry.db init
$ meltmark --db foundry.db --actor sam alloy add --code GJL250 --name "Grey iron 250" --family iron
$ meltmark --db foundry.db --actor sam customer add --code ACME --name "Acme Castings"
$ meltmark --db foundry.db --actor sam furnace add --code F1 --name "Induction 1" --kind induction --capacity-kg 1000
$ meltmark --db foundry.db --actor sam order add --code ORD-1 --customer ACME --alloy GJL250 --part PH-100 --quantity 40 --casting-weight-kg 12.5 --unit-price 45.99
$ meltmark --db foundry.db --actor sam order transition ORD-1 confirmed
$ meltmark --db foundry.db --actor sam heat add --code H-1 --furnace F1 --alloy GJL250
$ meltmark --db foundry.db --actor sam heat charge-add H-1 --kind pig_iron --description "Pig iron" --mass-kg 800
$ meltmark --db foundry.db report summary
$ meltmark --db foundry.db metrics
```

Add `--json` before the command for machine-readable output; the exit
code contract below holds either way. Invalid input fails loudly with a
typed error code on stderr — values are never silently clamped,
rounded or skipped.

See `docs/commands.md` for the full command reference (1230 commands),
`docs/architecture.md` for the design, `docs/commercial.md`,
`docs/scheduling-and-costs.md` and `docs/shop-floor.md` for those
workflows, and
`docs/operator-guide.md` and `docs/runbook.md` for running it. Money is
USD integer cents; mass is
integer grams (kilograms on the command line); chemistry percentages are
basis points (1 bp = 0.01%); dimensional inspection values are integer
micrometres (millimetres on the command line); energy is integer
milli-kWh (kWh on the command line).

## Container

```console
$ docker build -t meltmark .
$ docker run --rm -v meltmark-data:/data meltmark health
$ docker run --rm -v meltmark-data:/data -e MELTMARK_ACTOR=sam meltmark alloy list
```

The image installs locked dependencies, runs as a non-root user, stores
the database on the `/data` volume, and healthchecks with `meltmark
health`. `compose.yaml` wraps the same image with a named volume:

```console
$ docker compose run --rm meltmark init
$ docker compose run --rm meltmark --actor sam alloy list
```

For development, `.devcontainer/devcontainer.json` opens the locked
uv toolchain with the database initialised and health-checked.

## Observability

Three signals, all opt-in or stdout-clean:

- **Logs.** `--log-level INFO` (or `MELTMARK_LOG_LEVEL`) emits one JSON
  object per line on stderr at each command boundary, with the command,
  actor, exit code and duration. Stdout always carries only the
  payload, so `--json` output stays parseable.
- **Metrics.** `meltmark metrics` prints Prometheus text exposition:
  orders, heats, lots, purchase orders and work orders by status, open
  nonconformances and complaints, audit volume, schema version and
  build info. Scrape it, or write it to a node-exporter textfile
  collector directory on a timer. Nothing is pushed anywhere.
- **Error tracking.** Set `MELTMARK_SENTRY_DSN` to report unexpected
  exceptions to a Sentry project. Off by default; with a DSN only the
  exception and stack trace leave the machine — tracing and default
  PII collection are disabled and no database content is attached.
  Typed domain errors are answers, not bugs, and are never reported.

`meltmark health` checks SQLite integrity, foreign keys, schema
version and database file permissions, exiting 1 when unhealthy; it is
the container healthcheck.

## Data, backup and transfer

All state is one SQLite file, created `0600`, with append-only
migrations applied atomically on open. `backup PATH` writes a
consistent copy (refusing to overwrite) and `restore PATH` puts one
back onto a `--db` path that must not exist. `export` writes a
versioned JSON bundle of every recorded entity by business code and
`import` restores it into another database, reporting rejected rows
and exiting 1 on a partial import; older bundle versions still import.
Every mutation is audited with its actor in the same transaction, and
`audit list` reads that trail back.

## Validation and data quality

Input is validated at the boundary and never silently corrected:
fractional cents, sub-gram weights and finer-than-basis-point values
are refused rather than rounded, codes are length-capped and may not
contain whitespace, and timestamps must carry a timezone offset.
Bundle import validates the envelope against a declared Cerberus
schema (integer version, named sections, row objects) before any row
is written, then checks each row's fields against the closed section
specifications inside one transaction with a savepoint per row, so a
bad row is reported by section and index while good rows land.
`quality run` audits the recorded state itself — orphaned
references, impossible balances, stale statuses — with severities
and an explicit as-of date, so a run is reproducible.

## Architecture in brief

Declarations (closed vocabularies and transition tables) sit below
the SQLite store, domain modules own the rules, and the CLI only
parses and formats. Every mutation crosses one transaction boundary
and writes its audit row in the same transaction; values are always
bound parameters, identifiers come from closed allowlists, and
balances are derived in SQL rather than stored as mutable state.
`docs/architecture.md` describes the layering and the invariants
each layer may rely on.

## Operations

`docs/runbook.md` covers backup and restore drills, partial-import
recovery, schema upgrades and the health check; `docs/operator-guide.md`
walks the daily shop-floor flows, and `docs/quality-system.md` maps
the quality modules to the records an auditor asks for. The database
is one file: back it up with `backup`, keep the copy `0600`, and
test a restore before you need one.

## Configuration

| Variable | Meaning | Default |
| --- | --- | --- |
| `MELTMARK_DB` | SQLite database path | `meltmark.db` |
| `MELTMARK_ACTOR` | Actor recorded for mutations | unset (mutations refuse) |
| `MELTMARK_LOG_LEVEL` | Structured log level on stderr | `WARNING` |
| `MELTMARK_SENTRY_DSN` | Optional Sentry DSN for unexpected errors | unset (off) |

Command-line flags win over the environment. See `.env.example`.

## Exit codes

- `0` — answered
- `1` — negative or partial answer (for example a chemistry check that fails,
  an import where some rows were rejected, or an unhealthy `health` check)
- `2` — unusable input or environment

## Development

```console
$ uv sync --locked
$ uv run pytest
$ uv run ruff check . && uv run ruff format --check .
$ uv run mypy
$ uv run python scripts/check_duplication.py
```
