"""Data-quality audit: cross-entity consistency checks that no single
domain rule owns. Each check is one set-based query returning the
offending business codes; the audit reports, it never repairs. Date
checks bind an explicit as-of date so a run is reproducible."""

from datetime import datetime, timezone
from typing import Any

from meltmark import specs
from meltmark.store import Store
from meltmark.units import parse_date

# (check name, severity, description, SQL returning code + detail)
_CHECKS: tuple[tuple[str, str, str, str], ...] = (
    (
        "tooling_maintenance_without_repair",
        "warning",
        "Tooling in maintenance with no open repair explaining why",
        "SELECT t.code, t.kind AS detail FROM tooling t "
        "WHERE t.status = 'maintenance' AND NOT EXISTS ("
        "SELECT 1 FROM tooling_repairs r WHERE r.tooling_id = t.id "
        "AND r.status = 'open') ORDER BY t.code",
    ),
    (
        "active_campaign_without_lining_reading",
        "warning",
        "Active furnace campaign with no lining thickness reading",
        "SELECT c.code, f.code AS detail FROM furnace_campaigns c "
        "JOIN furnaces f ON f.id = c.furnace_id WHERE c.status = 'active' "
        "AND NOT EXISTS (SELECT 1 FROM lining_readings r "
        "WHERE r.campaign_id = c.id) ORDER BY c.code",
    ),
    (
        "spc_series_without_points",
        "info",
        "Active SPC series that has never recorded a point",
        "SELECT s.code, s.kind AS detail FROM spc_series s "
        "WHERE s.status = 'active' AND NOT EXISTS ("
        "SELECT 1 FROM spc_points p WHERE p.series_id = s.id) ORDER BY s.code",
    ),
    (
        "open_count_session_stale",
        "warning",
        "Count session still open more than 14 days after scheduling",
        "SELECT code, scheduled_on AS detail FROM count_sessions "
        "WHERE status != 'closed' "
        "AND scheduled_on < date(?, '-14 days') ORDER BY code",
    ),
    (
        "part_without_standard_cost",
        "info",
        "Part on a confirmed order with no active standard cost",
        "SELECT DISTINCT o.part_number AS code, o.code AS detail FROM orders o "
        "WHERE o.status IN ('confirmed', 'in_production') AND NOT EXISTS ("
        "SELECT 1 FROM standard_costs s WHERE s.part_number = o.part_number "
        "AND s.status = 'active') ORDER BY o.part_number",
    ),
    (
        "melted_heat_without_charge",
        "error",
        "Melted or poured heat with no charge lines recorded",
        "SELECT h.code, h.status AS detail FROM heats h "
        "WHERE h.status IN ('melted', 'poured') AND NOT EXISTS ("
        "SELECT 1 FROM charge_lines c WHERE c.heat_id = h.id) ORDER BY h.code",
    ),
    (
        "core_stock_negative",
        "error",
        "Core part whose derived on-hand stock is negative",
        "SELECT part_number AS code, CAST(on_hand AS TEXT) AS detail FROM ("
        "SELECT part_number, SUM(delta) AS on_hand FROM ("
        "SELECT part_number, quantity_good AS delta FROM core_production "
        "UNION ALL SELECT part_number, -quantity FROM core_issues "
        "UNION ALL SELECT item_code, delta_qty FROM inventory_adjustments "
        "WHERE item_kind = 'core_part') GROUP BY part_number) "
        "WHERE on_hand < 0 ORDER BY part_number",
    ),
    (
        "pattern_without_profile",
        "info",
        "Available pattern or core box with no storage/cost profile",
        "SELECT t.code, t.kind AS detail FROM tooling t "
        "WHERE t.status = 'available' AND NOT EXISTS ("
        "SELECT 1 FROM tooling_profiles p WHERE p.tooling_id = t.id) "
        "ORDER BY t.code",
    ),
    (
        "order_past_due_open",
        "warning",
        "Confirmed order past its due date and not completed",
        "SELECT code, due_date AS detail FROM orders "
        "WHERE status IN ('confirmed', 'in_production') "
        "AND due_date IS NOT NULL AND due_date < date(?) ORDER BY code",
    ),
    (
        "invoice_overdue_unpaid",
        "warning",
        "Issued invoice past due and not fully paid",
        "SELECT code, due_date AS detail FROM invoices "
        "WHERE status IN ('issued', 'partially_paid') "
        "AND due_date IS NOT NULL AND due_date < date(?) ORDER BY code",
    ),
    (
        "material_lot_negative_remaining",
        "error",
        "Material lot whose remaining mass is negative",
        "SELECT code, CAST(remaining_g AS TEXT) AS detail FROM material_lots "
        "WHERE remaining_g < 0 ORDER BY code",
    ),
    (
        "count_schedule_overdue",
        "warning",
        "Active count schedule whose next due date has passed",
        "SELECT code, next_due_on AS detail FROM count_schedules "
        "WHERE status = 'active' AND next_due_on < date(?) ORDER BY code",
    ),
    (
        "spc_series_without_limits",
        "info",
        "Active SPC series with neither specification limit declared",
        "SELECT code, kind AS detail FROM spc_series "
        "WHERE status = 'active' AND lsl_milli IS NULL AND usl_milli IS NULL "
        "ORDER BY code",
    ),
    (
        "tooling_life_exceeded",
        "warning",
        "Tool still available past its expected castings",
        "SELECT t.code, CAST(p.expected_castings AS TEXT) AS detail "
        "FROM tooling t JOIN tooling_profiles p ON p.tooling_id = t.id "
        "WHERE t.status = 'available' AND p.expected_castings IS NOT NULL "
        "AND (SELECT COALESCE(SUM(castings), 0) FROM tooling_usage u "
        "WHERE u.tooling_id = t.id) >= p.expected_castings ORDER BY t.code",
    ),
)


def audit(store: Store, severity: str | None = None, as_of: str | None = None) -> dict[str, Any]:
    """Run every consistency check, optionally only one severity.
    Findings carry the check name, severity, entity code and detail so
    an operator can act without re-running the query by hand. Date
    checks bind as_of (today when omitted) so a dated run reproduces."""
    if severity is not None:
        severity = specs.check_member(severity, ("error", "warning", "info"), "severity")
    day = parse_date(as_of, "as of") if as_of else datetime.now(timezone.utc).date()
    findings: list[dict[str, Any]] = []
    for name, check_severity, description, sql in _CHECKS:
        if severity is not None and check_severity != severity:
            continue
        params = (day.isoformat(),) if "?" in sql else ()
        for row in store.rows(sql, params):
            findings.append(
                {
                    "check": name,
                    "severity": check_severity,
                    "code": row["code"],
                    "detail": row["detail"],
                    "description": description,
                }
            )
    by_severity: dict[str, int] = {}
    for finding in findings:
        by_severity[finding["severity"]] = by_severity.get(finding["severity"], 0) + 1
    return {
        "as_of": day.isoformat(),
        "findings": findings,
        "finding_count": len(findings),
        "by_severity": by_severity,
        "checks_run": len(_CHECKS)
        if severity is None
        else sum(1 for _n, s, _d, _q in _CHECKS if s == severity),
    }


def check_names() -> list[dict[str, str]]:
    """The catalogue of checks the audit runs, for operators and docs."""
    return [
        {"check": name, "severity": severity, "description": description}
        for name, severity, description, _sql in _CHECKS
    ]
