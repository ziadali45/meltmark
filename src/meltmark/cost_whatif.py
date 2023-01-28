"""Cost what-if scenarios over the order roll-up.

A scenario scales named cost components by basis points (for example
material +1000 bp for a 10% price rise) and recomputes overhead, total,
and margin from the order's actual components, without touching stored
data. Component names are validated against the roll-up's vocabulary.
"""

from __future__ import annotations

from typing import Any

from meltmark import cost_rollup, standard_costs
from meltmark.errors import ValidationError
from meltmark.store import Store

COMPONENTS = (
    "material_mc",
    "sand_mc",
    "lab_mc",
    "labour_mc",
    "energy_mc",
    "tooling_mc",
)


def _validate_adjustments(adjustments_bp: dict[str, int]) -> None:
    for name, bp in adjustments_bp.items():
        if name not in COMPONENTS:
            raise ValidationError(
                f"unknown cost component {name!r}; expected one of {', '.join(COMPONENTS)}"
            )
        if bp <= -10_000:
            raise ValidationError(f"adjustment for {name} must be above -10000 bp, got {bp}")


def scenario(store: Store, order_code: str, adjustments_bp: dict[str, int]) -> dict[str, Any]:
    """Recompute one order's cost under component adjustments in bp."""
    _validate_adjustments(adjustments_bp)
    actual = cost_rollup.order_cost(store, order_code)
    rates = standard_costs.active_cost_rates(store)
    adjusted: dict[str, int] = {}
    for name in COMPONENTS:
        bp = adjustments_bp.get(name, 0)
        base = int(actual[name])
        adjusted[name] = (base * (10_000 + bp) + 5_000) // 10_000 if bp else base
    component_total = sum(adjusted.values())
    overhead_mc = (component_total * int(rates["overhead_bp"]) + 5_000) // 10_000
    total_mc = component_total + overhead_mc
    revenue_mc = int(actual["revenue_cents"]) * 1000
    margin_mc = revenue_mc - total_mc
    good_qty = int(actual["good_qty"])
    return {
        "order_code": actual["order_code"],
        "adjustments_bp": dict(sorted(adjustments_bp.items())),
        "actual_total_mc": actual["total_mc"],
        "actual_margin_mc": actual["margin_mc"],
        **adjusted,
        "component_total_mc": component_total,
        "overhead_mc": overhead_mc,
        "total_mc": total_mc,
        "total_delta_mc": total_mc - int(actual["total_mc"]),
        "margin_mc": margin_mc,
        "margin_delta_mc": margin_mc - int(actual["margin_mc"]),
        "margin_bp": margin_mc * 10_000 // revenue_mc if revenue_mc else 0,
        "cost_per_good_casting_mc": total_mc // good_qty if good_qty else None,
        "break_even_unit_price_cents": (
            -(-total_mc // (int(actual["quantity"]) * 1000)) if actual["quantity"] else None
        ),
    }


def sensitivity(store: Store, order_code: str, step_bp: int = 1000) -> dict[str, Any]:
    """Total-cost effect of raising each component alone by ``step_bp``.

    Ranked by impact, so the component that moves margin most is first.
    """
    if step_bp <= 0:
        raise ValidationError(f"sensitivity step must be positive, got {step_bp}")
    actual = cost_rollup.order_cost(store, order_code)
    rows = []
    for name in COMPONENTS:
        result = scenario(store, order_code, {name: step_bp})
        rows.append(
            {
                "component": name,
                "base_mc": int(actual[name]),
                "step_bp": step_bp,
                "total_delta_mc": result["total_delta_mc"],
                "margin_bp": result["margin_bp"],
            }
        )
    rows.sort(key=lambda row: (-int(row["total_delta_mc"]), row["component"]))
    return {
        "order_code": actual["order_code"],
        "step_bp": step_bp,
        "actual_total_mc": actual["total_mc"],
        "components": rows,
    }
