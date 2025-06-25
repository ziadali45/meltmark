# Architecture

Meltmark is a single-process Python CLI over one SQLite database. There is
no server; the runtime dependencies are structlog for structured JSON
logging, prometheus-client for metrics and sentry-sdk for opt-in error
tracking.

## Layers

1. **Declarations** (`specs.py`) — closed vocabularies (alloy families,
   statuses, route steps, reason codes, treatment and inspection kinds),
   element symbols, and the state-machine transition tables. One home per
   piece of knowledge.
2. **Store** (`store.py`, `migrations.py`) — SQLite connection, append-only
   contiguity-checked migrations (schema version 108, including indexes on
   foreign-key and status lookup columns), the one transaction
   boundary (`BEGIN IMMEDIATE`; nested calls join the outer transaction),
   savepoints for import rows, and the audit writer. `Store.audited` is
   the boundary most mutations cross: a required cleaned actor inside
   the transaction, with the audit row written in the same transaction
   only when the block succeeds; `Store.mutation` remains for the few
   operations that audit several rows. Values are always bound parameters;
   IN-lists are bound as one JSON parameter through `json_each`, and list
   queries share one optional-filter builder (`Store.filtered`).
3. **Domain** — validation and cross-entity rules, one module per entity
   or seam: reference data (`alloys.py`, `customers.py`, `tooling.py`,
   `furnaces.py`), orders and heats (`orders.py`, `heats.py`), production
   (`molds.py`, `cores.py`, `ladles.py`, `pouring.py`, `returns.py`,
   `lots.py`, `route.py`, `treatment.py`, `treatment_cycles.py`), quality
   (`inspection_plans.py`, `inspections.py`, `nonconformances.py`),
   inventory/energy/maintenance (`materials.py`, `energy.py`,
   `maintenance.py`, with `assets.py` resolving furnace/ladle/treatment
   unit behind one vocabulary), commercial (`rate_cards.py`,
   `quotations.py`, `quote_costing.py`, `quote_decisions.py`,
   `quote_margin.py`, `suppliers.py`, `purchasing.py`,
   `goods_receipts.py`, `supplier_reports.py`, `shipments.py`,
   `fulfilment.py`, `invoices.py`, `credit_notes.py`, `payments.py`,
   `receivables.py`), scheduling (`scheduling.py`, `due_risk.py`),
   reporting (`reports.py`, `production_reports.py`, `scrap_costs.py`,
   `traceability.py`), operations depth (`sand.py` batches/tests/stock,
   `lab.py` spectrometer readings, correction mass balance and heat
   release, `crew.py` employees/skills/shifts/labour, `safety.py`
   incidents/permits/emissions/inspections, `rma.py` customer returns),
   shop floor (`pattern_shop.py`, `pattern_dimensions.py`,
   `tooling_life.py`, `tooling_forecast.py` tooling lifecycle;
   `core_shop.py`, `core_inventory.py`, `core_forecast.py` core shop;
   `campaigns.py`, `campaign_life.py`, `campaign_forecast.py` furnace
   campaigns; `spc.py`, `spc_stats.py`, `spc_import.py`, `spc_trend.py`
   statistical process control; `cycle_counts.py`, `count_adjust.py`,
   `count_schedules.py`, `count_trend.py` cycle counts;
   `standard_costs.py`, `cost_rollup.py`, `cost_whatif.py` cost
   roll-up; `data_quality.py`, `shop_reports.py`, `sand_forecast.py`
   audits and forecasts), shared spines (`transitions.py` status
   changes, `Store.by_code` business-code getters), and system
   (`exporting*.py`, `transfer.py`, `importing_*.py`, `bundle_rows.py`,
   `backup.py`, `audit.py`, `health.py`). Check-then-write rules re-read
   inside the transaction.
   Every mutation requires a non-blank actor and writes an audit row in
   the same transaction.
4. **CLI** (`cli.py` plus one `cli_*.py` module per command group,
   `render.py`) — parse, call the domain, format. The CLI computes nothing
   domain-shaped; renderers only format. `cli.py` only assembles the
   groups and owns the process boundary: configuration, logging, exit
   codes.

Configuration is injected (`config.py`): the domain never reads the
environment. The CLI reads `MELTMARK_DB`, `MELTMARK_ACTOR` and
`MELTMARK_LOG_LEVEL` as defaults for its flags (see `.env.example`).

## Quantities

Money is USD integer cents, parsed with `Decimal` and refusing fractional
cents. Percentages that price money (invoice tax, rate-card overhead)
are basis points applied with round-half-up; splits that must sum
exactly (line tax, payment allocation, cost components, energy and
material shares) use largest-remainder with ties broken by position.
Mass is integer grams (kilograms on the command line). Chemistry
and recipe percentages are integer basis points. Dimensional inspection
values are integer micrometres (millimetres on the command line) and
hardness integer Brinell HB, so verdicts are exact. Spectrometer
readings are integer ppm (100 ppm = 1 bp, so spec comparison is exact);
sand moisture and clay are basis points, permeability integer AFS,
green strength deci-kPa; labour is integer minutes at cents per minute
with overtime past 480 minutes a day at time-and-a-half, costed in
exact milli-cents. Energy is integer
milli-kWh priced in cents per kWh. Lining thickness is integer tenths
of a millimetre; SPC values are integer milli-units with Decimal
statistics at four places; forecasts take explicit as-of dates and
state their rate basis, never reading the wall clock. Charge, stock
and energy costs are
exact: a sub-cent remainder is reported, never rounded away. Yield, scrap
rates, lining wear and available returns are derived from recorded masses
and
counts in SQL, never stored as mutable balances. Reports aggregate in
SQL; Python only derives basis points from aggregated integers.

## Errors and exit codes

Typed errors carry stable codes (`validation`, `not_found`, `conflict`,
`invalid_transition`, `partial`, `store`) and the exit code the CLI must
use: `0` answered, `1` negative or partial answer, `2` unusable input or
environment. Invalid input fails loudly; nothing is clamped, defaulted, or
skipped silently. A partial import reports every rejected row and exits 1.

## Logging and health

Structured logs are JSON, one object per line on stderr via structlog
(`observability.py`), configured by `--log-level` /
`MELTMARK_LOG_LEVEL` (default `WARNING`). The CLI logs command start,
completion and failure with command, actor, exit code and duration;
stdout carries only the payload. The audit table remains the durable
record of who changed what. `meltmark health` checks SQLite integrity,
foreign-key violations, schema version against the shipped migrations,
and database file mode; integrity/foreign-key/schema problems exit 1,
loose file permissions are reported as degraded with exit 0. The
container image healthchecks with it.

## Data and egress

All data stays in the local database file (created `0600`, as are
backups). The only outputs are stdout, stderr logs, and an export bundle
or backup the operator explicitly asks for; nothing is sent over a
network. There are no secrets to configure; the actor is attribution for
the audit trail, not authentication (see `SECURITY.md`).
