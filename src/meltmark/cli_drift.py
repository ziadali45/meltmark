"""Calibration drift commands: instrument drift profiles
and the interval-fit report."""

from __future__ import annotations

from meltmark import drift
from meltmark.cli_common import Group

group = Group("drift", "calibration drift analytics")

group.listing(
    "instruments",
    "drift profile per instrument, worst tolerance use first",
    "instruments",
    drift.instrument_profiles,
)
group.reporting(
    "report",
    "out-of-tolerance visits and interval recommendations",
    drift.report,
    "instruments_over_tolerance",
)

register = group.register
