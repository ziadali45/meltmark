"""Calibration uncertainty budgets for foundry instruments (GUM).

Each budget belongs to one instrument and measurand. Components carry
a half-width in the instrument's milli-units and a distribution; the
standard uncertainty divides by the distribution's divisor, variances
add exactly as fractions, and the combined standard uncertainty is
the square root rounded to the nearest milli-unit. The expanded
uncertainty multiplies by the coverage factor (k=2 by default) and
the test uncertainty ratio judges it against the instrument
tolerance: 4:1 or better is adequate.
"""

from typing import Any

from meltmark import calibration, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.uncertainty_eval import evaluate as _evaluate
from meltmark.units import clean_code, clean_text, parse_date, require_positive

_SELECT = (
    "SELECT b.*, i.code AS instrument_code, i.tolerance_milli, i.unit "
    "FROM uncertainty_budgets b JOIN instruments i ON i.id = b.instrument_id"
)


def create_budget(
    store: Store,
    actor: str | None,
    code: str,
    instrument_code: str,
    measurand: str,
    measured_on: str,
    coverage_k: int = 2,
    notes: str = "",
) -> dict[str, Any]:
    """Open a budget for an instrument. Coverage factor is a small
    positive integer; anything else would make the expanded
    uncertainty incomparable between budgets."""
    code = clean_code(code, "budget code")
    measurand = clean_text(measurand, "measurand")
    day = parse_date(measured_on, "measured on")
    if coverage_k < 1 or coverage_k > 4:
        raise ValidationError(f"coverage factor k must be 1..4, got {coverage_k}")
    with store.audited(actor, "create", "uncertainty_budget", code) as entry:
        instrument = calibration.get_instrument(store, instrument_code)
        entry.detail = f"instrument={instrument['code']} measurand={measurand}"
        store.insert_unique(
            "INSERT INTO uncertainty_budgets (code, instrument_id, measured_on, "
            "measurand, coverage_k, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                instrument["id"],
                day.isoformat(),
                measurand,
                coverage_k,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "uncertainty budget",
            code,
        )
    return get_budget(store, code)


def get_budget(store: Store, code: str) -> dict[str, Any]:
    """One budget with components and its evaluated uncertainty."""
    row = store.by_code(_SELECT + " WHERE b.code = ?", code, "uncertainty budget")
    row["components"] = store.rows(
        "SELECT * FROM uncertainty_components WHERE budget_id = ? ORDER BY source",
        (row["id"],),
    )
    row.update(_evaluate(row, row["components"]))
    return row


def list_budgets(store: Store, instrument_code: str | None = None) -> Rows:
    """Budgets newest first, each evaluated. Component rows come from
    one grouped fetch, not a query per budget."""
    budgets = store.filtered(
        _SELECT,
        [("i.code = ?", instrument_code)],
        "b.measured_on DESC, b.code",
    )
    if not budgets:
        return budgets
    components = store.in_rows(
        "SELECT * FROM uncertainty_components WHERE budget_id IN "
        "(SELECT value FROM json_each(?)) ORDER BY source",
        [b["id"] for b in budgets],
    )
    by_budget: dict[int, list[dict[str, Any]]] = {}
    for component in components:
        by_budget.setdefault(int(component["budget_id"]), []).append(component)
    for budget in budgets:
        budget["components"] = by_budget.get(int(budget["id"]), [])
        budget.update(_evaluate(budget, budget["components"]))
    return budgets


def add_component(
    store: Store,
    actor: str | None,
    code: str,
    budget_code: str,
    source: str,
    distribution: str,
    half_width_milli: int,
    basis: str = "",
) -> dict[str, Any]:
    """Add one component. One row per source per budget, so a source
    is never double-counted by accident; revise by a new budget."""
    code = clean_code(code, "component code")
    source = specs.check_member(source, specs.UNCERTAINTY_SOURCES, "source")
    distribution = specs.check_member(distribution, specs.UNCERTAINTY_DISTRIBUTIONS, "distribution")
    require_positive(half_width_milli, "half width")
    with store.audited(actor, "add_component", "uncertainty_budget", budget_code) as entry:
        budget = get_budget(store, budget_code)
        entry.code = budget["code"]
        entry.detail = f"source={source} {distribution} half_width={half_width_milli}"
        if any(c["source"] == source for c in budget["components"]):
            raise ConflictError(f"budget {budget['code']} already has a {source} component")
        store.insert_unique(
            "INSERT INTO uncertainty_components (code, budget_id, source, distribution, "
            "half_width_milli, basis, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                budget["id"],
                source,
                distribution,
                half_width_milli,
                basis.strip(),
                entry.actor,
                utc_now(),
            ),
            "uncertainty component",
            code,
        )
    return get_budget(store, budget_code)


def uncertainty_report(store: Store) -> dict[str, Any]:
    """Latest budget per instrument judged for adequacy, plus active
    instruments with no budget at all. A stale budget does not hide a
    newer one: only the latest per instrument is judged."""
    budgets = list_budgets(store)
    latest: dict[str, dict[str, Any]] = {}
    for budget in budgets:
        latest.setdefault(str(budget["instrument_code"]), budget)
    judged = [
        {
            "instrument_code": code,
            "budget_code": budget["code"],
            "measurand": budget["measurand"],
            "expanded_milli": budget["expanded_milli"],
            "tolerance_milli": budget["tolerance_milli"],
            "tur_bp": budget["tur_bp"],
            "adequate": budget["adequate"],
        }
        for code, budget in sorted(latest.items())
    ]
    without = store.rows(
        "SELECT code, name, kind FROM instruments WHERE status = 'active' "
        "AND id NOT IN (SELECT instrument_id FROM uncertainty_budgets) ORDER BY code"
    )
    return {
        "instruments_judged": len(judged),
        "adequate": sum(1 for row in judged if row["adequate"]),
        "inadequate": [row for row in judged if not row["adequate"]],
        "without_budget": without,
        "budgets": judged,
    }
