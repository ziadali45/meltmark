"""Pure uncertainty evaluation: variances add as exact fractions, the
combined standard uncertainty is their square root, and the test
uncertainty ratio judges the expanded uncertainty against tolerance.
Kept apart from persistence so the arithmetic is testable alone."""

import math
from fractions import Fraction
from typing import Any

from meltmark import specs


def evaluate(budget: dict[str, Any], components: list[dict[str, Any]]) -> dict[str, Any]:
    """Combined/expanded uncertainty and TUR for one budget.

    Each component's variance is half_width^2 / divisor^2 as an exact
    fraction; contribution share is its variance over the total.
    Rounding happens once, at the combined standard uncertainty.
    """
    variances: list[tuple[dict[str, Any], Fraction]] = []
    for component in components:
        divisor_squared = specs.DISTRIBUTION_DIVISOR_SQUARED[component["distribution"]]
        variance = Fraction(int(component["half_width_milli"]) ** 2, divisor_squared)
        variances.append((component, variance))
    total_variance = sum((variance for _, variance in variances), Fraction(0))
    combined = round(math.sqrt(float(total_variance))) if total_variance else 0
    expanded = combined * int(budget["coverage_k"])
    tolerance = int(budget["tolerance_milli"])
    tur_bp = tolerance * 10_000 // expanded if expanded else None
    contributions = [
        {
            "source": component["source"],
            "distribution": component["distribution"],
            "half_width_milli": int(component["half_width_milli"]),
            "variance_share_bp": (int(variance * 10_000 / total_variance) if total_variance else 0),
        }
        for component, variance in sorted(variances, key=lambda pair: -pair[1])
    ]
    return {
        "combined_standard_milli": combined,
        "expanded_milli": expanded,
        "coverage_k": int(budget["coverage_k"]),
        "tolerance_milli": tolerance,
        "tur_bp": tur_bp,
        "adequate": bool(tur_bp is not None and tur_bp >= specs.TUR_ADEQUATE_BP),
        "contributions": contributions,
    }
