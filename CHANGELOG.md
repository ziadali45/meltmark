# Changelog

## Unreleased

## 0.13.0 — 2026-05-25

- Plant registers completed: fire extinguishers with check and
  service clocks, steam traps with blow-through pricing and
  repair payback, and pressure vessels with corrosion rate and
  remaining-life examinations, each with judged readings, a
  report, and bundle sections.
- Bundle import is idempotent with recorded import runs and
  lineage: a repeated bundle is recognised by digest and
  skipped, and every import envelope is validated against the
  declared schema before any row is restored.
- Analytics depth across the plant: quotation conversion,
  supplier delivery adherence, customer on-time delivery, NCR
  and WIP ageing, order-book due-date risk, and warranty
  customer profiles, all seeded and asserted end to end.
- Shared spines throughout: entity getters and listers, CLI
  action factories and argument declarations, bundle field
  specifications, migration column fragments, and canonical
  audit codes, with the duplication gate green. 1238 CLI
  commands.

## 0.12.0 — 2026-03-10

- Casting simulation runs with finding-gated approval and scored
  actuals; LEV hoods, lubrication points, bulk-gas tanks,
  degassing units and shell-room builds with judged readings.
- Metal surcharge indexes, consignment stock, freight carriers
  with booking variance and claims, core shooters, health
  surveillance, tool crib and wax room.
- Die-casting cells and dies with shot-count service intervals,
  grinding wheels gated on ring tests, returnable packaging on
  deposit, visitor and contractor passes, pattern-store climate
  zones, refractory brick store with a drying gate, and paint
  booths with airflow verdicts and priced filter changes.
- Store hardening: busy timeout for concurrent CLI use and
  identifier checks on audited inserts. Bundle version 9 carries
  every new section; older bundles still import. 1106 CLI
  commands.

## 0.11.0 — 2025-12-20

- Heat sequencing: furnace sequence plans with changeover rules,
  exact ordering for small plans and greedy ordering beyond, and
  release refused while any step runs late.
- Charge optimisation: cheapest integer-kg blend meeting a chemistry
  window from priced candidates, with carbon as tie-break.
- Plant systems: cooling-water chemistry, compressed-air leak
  costing, burner flue and safeguard tests, quench baths, shot
  blast, induction coils, coating lines, sand reclamation, core
  storage, fettling cells, shakeout lines, dispatch yard and
  pattern racks, each with judged readings and a report.
- Bundle version 9 carries every new section; older bundles still
  import. 962 CLI commands.

## 0.10.0 — 2025-10-15

- Occupational hygiene: respirable silica sampling with 8-hour TWA
  verdicts, noise dosimetry with criterion/exchange-rate dose,
  heat-stress WBGT surveys against metabolic-category limits, and
  respirator fit testing with harmonic-mean overall factor and
  annual retest tracking. Exposure surveys share one coverage rule
  and by-area report.
- Safety systems: lockout/tagout procedures gated on complete
  energy-source isolation, hot-work permits gated on required
  checks with a thirty-minute fire watch, dust-collector
  inspections judged by differential-pressure band and component
  findings, and forklift pre-shift checklists that take a truck
  out of service on any critical finding.
- Bundle version 9 carries every new section; older bundles still
  import. 848 CLI commands.

## 0.9.0 — 2025-07-28

- Observability: Prometheus metrics command emitting recorded foundry
  state, optional Sentry error tracking initialised only from
  `MELTMARK_SENTRY_DSN` (off by default), compose and devcontainer
  for the existing Dockerfile.
- Quality depth: customer quality agreements, special characteristics,
  customer-specific requirements, first-article inspection, 8D problem
  solving, deviation/concession requests, sampling severity switching,
  calibration uncertainty budgets, layered-audit effectiveness.
- Operations depth: supplier PPAP linkage and cost-recovery claims,
  moulding line balancing, core-shop capacity and trend, heat
  sequencing, tooling locations and fleet costs, melt treatments with
  fade checks, weld repairs, sample casting trials.
- Reporting depth: scrap/rework Pareto, melt-shop and finishing
  queues, sand trend, chemistry capability, traceability completeness,
  alloy mix, customer concentration, stock cover and velocity, heat
  and mold yield, campaign summary, supplier delivery adherence,
  inspection plan coverage and outcomes, WIP and NCR ageing, order
  book, intake and on-time delivery, charge mix, heat sizes, quote
  conversion.
- Bundle version 8 carries every new section; older bundles still
  import. 725 CLI commands.

## 0.8.0 — 2025-03-27

- Launch and operations depth: APQP programmes with phase gates and
  launch readiness, cost of quality by bucket and customer, energy
  budgets with variance alerts and kWh-per-tonne intensity, supplier
  development plans, visits, improvement projects and phase-outs.
- Production planning: charge profiles and MRP runs netting charge
  materials and cores, capacity simulation with bottleneck reporting,
  customer scorecards, warranty analysis, safe-launch containment,
  OEE and downtime, layered-audit scheduling, heat-treatment
  qualification with TUS/SAT surveys.
- Refractory lining campaigns with wear forecasts, process
  validation protocols (IQ/OQ/PQ, run-at-rate) with frozen acceptance
  criteria, shift handovers, and carbon accounting with dated
  emission factors and monthly intensity targets.
- Bundle version 7 carries every new section; older bundles still
  import with missing sections empty. Command reference: 611.

## 0.7.0 — 2024-11-27

- Quality system: engineering change control with revision
  supersession blocking new orders, finished-goods warehouse with
  bins/putaway/dispatch staging, instrument calibration with
  out-of-tolerance impact, supplier quality with audits, scorecards,
  8D corrective actions and an approved-supplier gate, training and
  competency matrix, document control, waste and utilities.
- Recall scope and mock-recall drills, FMEA and control plans,
  packaging and label checks, internal audit programme, measurement
  system analysis, PPAP submissions, customer complaints and layered
  process audits, all feeding one management-review report.
- Bundle version 6 carries every quality-system section; older
  bundles still import with missing sections empty.

## 0.6.1 — 2024-08-29

- Rework of a lot whose route step row is missing (for example in
  imported data) now fails with a typed conflict instead of an
  internal error.
- The data-quality audit binds an explicit as-of date
  (`quality run --as-of`) instead of reading the database clock, so
  findings are reproducible for a fixed date.
- Bundle import replays a recorded melt without recounting lining
  wear, replacing the compensating furnace rewrite.

## 0.6.0 — 2024-07-31

- Pattern shop and tooling lifecycle: storage/cost profiles,
  inspections, repairs, dimensional checks, usage counts, exact
  amortisation per casting, retirement, life forecast, overdue
  inspections and repair burden.
- Core shop: machines, sand/binder recipes, production batches with
  defect reconciliation, derived core inventory, mold assembly
  checks, stock cover, yield by machine/recipe and pass rate.
- Furnace campaigns and refractory: lining campaigns with derived
  heats, consumption, thickness readings, power readings, end
  criteria and wear/heat-limit forecast.
- SPC and quality analytics: milli-unit series, exact Decimal
  mean/sigma/Cp/Cpk, out-of-control rules, capability report,
  chemistry and inspection imports, drift; data-quality audit with
  fourteen checks and a dated shop-health roll-up.
- Cycle counts: scheduled counts for material, tooling and cores,
  variance investigation with second-actor approval, recurring
  schedules, accuracy trend, repeat offenders and shrinkage.
- Full cost roll-up: standard costs and rates, exact milli-cent
  order/lot cost with sand, lab, labour, energy, tooling and scrap
  burden, margin and variance reports, what-if and sensitivity.
- Sand stock cover and test health; monthly energy intensity and
  asset share.
- Bundle version 5 covers all shop-floor sections; versions 1 to 4
  still import, audit append-only. 335 CLI commands.

## 0.5.0 — 2024-04-02

- Molding sand: batches with declared ranges for moisture, clay,
  permeability and green strength, judged tests (near-edge warns,
  out-of-spec fails), preparation/reclamation/discard stock events,
  and mold consumption that refuses out-of-spec or untested sand,
  with exact sand cost per mold.
- Melt chemistry lab: spectrometer readings in exact ppm compared
  with the alloy specification, correction-addition planning by mass
  balance (ferroalloy to target, base metal to dilute, capped at 5%
  of melt mass), recorded corrections, heat release/hold decisions
  that block pouring, and certificates of analysis per heat or lot.
- Crew and shifts: employees with roles, rates and expiring skill
  certifications, midnight-wrapping shifts, overlap-checked rosters,
  labour booking against heats, orders, work orders and route steps
  with daily overtime at time-and-a-half, labour cost per order, and
  skill-gated sign-off for pouring, heat treatment and inspection.
- Safety and permits: incident and near-miss records, a permit
  register with expiry alerts (expired, suspended or revoked furnace
  permits block melting), emissions judged against limits, equipment
  inspections with overdue reporting, and a safety summary report.
- Customer returns: authorisation against shipments, received
  quantities, disposition to rework, scrap, restock or a linked
  credit note, and return rates by customer and alloy.
- Bundle version 4 covers sand, lab, crew, safety and returns;
  version 1, 2 and 3 bundles still import, audit append-only.
- Schema migrations 16-21, the last adding indexes on foreign-key and
  status lookup columns; CLI grows from 182 to 230 commands. Invoice
  and payment balances are computed in SQL instead of per-row queries.

## 0.4.0 — 2023-10-14

- Quotations: rate cards, priced lines with tooling charges, exact cost
  build-up (micro-cent components, half-up overhead, largest-remainder
  splits), send/accept/reject/expire, accept creates confirmed orders,
  and a quote-versus-actual margin report.
- Purchasing: suppliers with lead time and payment terms, purchase
  orders with priced lines, goods receipts creating linked material
  lots (ferroalloy chemistry certificate required), partial receipts,
  and supplier spend/lead-time reporting.
- Shipments of QC-accepted castings only, exact packing weights,
  dispatch/delivery, order fulfilment and backorder reports.
- Invoicing from shipments (never past shipped value) with basis-point
  tax rounding half-up and largest-remainder line tax, credit notes
  linked to nonconformances or returns, payment allocation (explicit,
  oldest-first, proportional), ageing and customer statements.
- Production calendar: heat, treatment, pour and maintenance bookings
  with SQL overlap conflict detection, maintenance windows blocking
  treatment cycles, reschedule history, and due-date risk reporting.
- Scrap events with reason and step, scrap cost by reason/alloy/period,
  rework cost, and first-pass yield trend.
- Bundle version 3 covers the commercial, scheduling and scrap sections;
  version 1 and 2 bundles still import, audit append-only preserved.
- Schema migrations 10-15; CLI grows from 117 to 182 commands. New
  guides: commercial, scheduling-and-costs, operator guide, runbook.

## 0.3.1 — 2023-06-12

- Aggregate queries return a row or raise a typed store error; no bare
  asserts remain in the domain layer, and completing a missing route step
  is a typed conflict.

## 0.3.0 — 2023-05-29

- Charge-material inventory: lots of ingot, scrap, returns and ferroalloys
  with supplier, grade and certificate chemistry; heats charged from stock
  FIFO or by named lot with exact gram accounting, loud insufficient-stock
  failure, stocktake adjustments, valuation and low-stock reporting.
- Energy: cumulative meter readings per furnace, ladle and treatment unit;
  exact milli-kWh entries per heat and treatment cycle with cost, energy
  per tonne of charge by alloy and period, and energy cost allocation to
  orders with unallocated energy reported.
- Maintenance: preventive plans firing on calendar, heats-since-last-run
  or lining-remaining triggers; work orders for preventive work,
  breakdowns, relining and inspection; asset out-of-service state blocks
  heats, pours and cycles; relining records reset lining life; downtime
  and overdue reporting.
- Bundle version 2: export/import now covers production, treatment,
  quality, inventory, energy, maintenance and the audit trail (appended,
  never wiped), with per-row errors and a fresh-database round trip.
  Version 1 bundles still import.
- Schema migrations 7-9; CLI grows from 93 to 117 commands.

## 0.2.0 — 2022-12-17

- Production depth: molds and cores with gating/riser yield arithmetic and
  mold-to-heat allocation; ladles, pours with temperature-window validation
  and returns accounting; casting lots and the finishing route with rework
  loops; heat-treatment units and cycles with overlap detection, hardness
  results against the alloy spec, and certificates.
- Quality: inspection plans with dimensional (micrometre), hardness (HB)
  and pass/fail NDT/visual checks; lot inspections with judged results and
  accept/reject decisions; nonconformance records with dispositions.
- Reports: yield/scrap by alloy and period, WIP by route step, furnace,
  ladle and treatment-unit utilisation, and full order -> heat -> mold ->
  lot -> inspection traceability, all aggregated in SQL.
- Operations: structured JSON logging (structlog) on stderr with
  `--log-level` / `MELTMARK_LOG_LEVEL`, environment defaults for database
  and actor, a `health` command, a container image with locked
  dependencies, non-root user and healthcheck, and a release workflow that
  verifies the tag against the package version and smoke-tests artifacts
  without publishing.
- Alloy hardness specifications, exported and imported with the bundle.
- Schema migrations 2-6; CLI grows from 32 to 93 commands.

## 0.1.0 — 2022-06-18

- Initial release: alloys with chemistry specifications, customers, patterns
  and core boxes, furnaces, casting orders with a guarded state machine, heats
  with charge composition and yield arithmetic, summary reporting, JSON
  import/export, backup/restore, and an audit trail.
