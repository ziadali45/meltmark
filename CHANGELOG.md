# Changelog

## Unreleased

## 0.4.0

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

## 0.3.1

- Aggregate queries return a row or raise a typed store error; no bare
  asserts remain in the domain layer, and completing a missing route step
  is a typed conflict.

## 0.3.0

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

## 0.2.0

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

## 0.1.0

- Initial release: alloys with chemistry specifications, customers, patterns
  and core boxes, furnaces, casting orders with a guarded state machine, heats
  with charge composition and yield arithmetic, summary reporting, JSON
  import/export, backup/restore, and an audit trail.
