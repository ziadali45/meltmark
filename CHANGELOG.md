# Changelog

## Unreleased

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
