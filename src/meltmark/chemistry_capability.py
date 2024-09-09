"""Chemistry capability: how centred and capable melt chemistry is
against each alloy's element limits.

Spectrometer readings (ppm) are compared with chemistry limits
(basis points; 1 bp = 100 ppm). For each alloy and element the
report gives count, mean, spread, out-of-limit share and a Cpk
estimate in thousandths, so a drifting element is visible before
heats start failing.
"""

import math
from typing import Any

from meltmark.store import Store


def _capability(values: list[int], low_ppm: int, high_ppm: int) -> dict[str, Any]:
    count = len(values)
    mean = sum(values) / count
    variance = sum((value - mean) ** 2 for value in values) / count
    sigma = math.sqrt(variance)
    outside = sum(1 for value in values if value < low_ppm or value > high_ppm)
    if sigma > 0:
        cpu = (high_ppm - mean) / (3 * sigma)
        cpl = (mean - low_ppm) / (3 * sigma)
        cpk_milli = int(min(cpu, cpl) * 1000)
    else:
        cpk_milli = None
    return {
        "readings": count,
        "mean_ppm": int(mean),
        "sigma_ppm": int(sigma),
        "min_ppm": min(values),
        "max_ppm": max(values),
        "outside_limits": outside,
        "outside_bp": outside * 10_000 // count,
        "cpk_milli": cpk_milli,
        "capable": cpk_milli is not None and cpk_milli >= 1330,
    }


def chemistry_capability(store: Store, alloy_code: str | None = None) -> dict[str, Any]:
    rows = store.rows(
        "SELECT a.code AS alloy_code, c.element, c.min_bp, c.max_bp, "
        "re.ppm FROM chemistry c "
        "JOIN alloys a ON a.id = c.alloy_id "
        "JOIN heats h ON h.alloy_id = a.id "
        "JOIN spectrometer_readings sr ON sr.heat_id = h.id "
        "JOIN reading_elements re ON re.reading_id = sr.id "
        "AND re.element = c.element "
        "WHERE (? IS NULL OR a.code = ?) ORDER BY a.code, c.element",
        (alloy_code, alloy_code),
    )
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        key = (str(row["alloy_code"]), str(row["element"]))
        entry = grouped.setdefault(
            key,
            {
                "alloy_code": key[0],
                "element": key[1],
                "low_ppm": int(row["min_bp"]) * 100,
                "high_ppm": int(row["max_bp"]) * 100,
                "values": [],
            },
        )
        entry["values"].append(int(row["ppm"]))
    elements = []
    incapable = []
    for entry in grouped.values():
        stats = _capability(entry["values"], entry["low_ppm"], entry["high_ppm"])
        elements.append(
            {
                "alloy_code": entry["alloy_code"],
                "element": entry["element"],
                "low_ppm": entry["low_ppm"],
                "high_ppm": entry["high_ppm"],
                **stats,
            }
        )
        if not stats["capable"]:
            incapable.append(f"{entry['alloy_code']}:{entry['element']}")
    return {"elements": elements, "incapable": incapable}
