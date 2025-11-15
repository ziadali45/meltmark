"""Metal surcharge: period points once only, quoting floored
at zero unless falls pass through, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import surcharge
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _index(store: Store) -> None:
    surcharge.create_index(store, ACTOR, "IDX-AL", "Aluminium index", "aluminium", 240)


def test_movement_and_quote(foundry: Store) -> None:
    _index(foundry)
    surcharge.record_point(foundry, ACTOR, "SP-1", "IDX-AL", "2026-11", 252)
    index = surcharge.record_point(foundry, ACTOR, "SP-2", "IDX-AL", "2026-12", 264)
    assert index["movement_cents_per_kg"] == 24
    assert index["movement_bp"] == 1000
    quote = surcharge.quote_surcharge(foundry, "IDX-AL", 1000)
    assert quote["period"] == "2026-12"
    assert quote["surcharge_cents"] == 24000


def test_period_recorded_once_and_validated(foundry: Store) -> None:
    _index(foundry)
    surcharge.record_point(foundry, ACTOR, "SP-1", "IDX-AL", "2026-12", 264)
    with pytest.raises(ConflictError, match="already has a point"):
        surcharge.record_point(foundry, ACTOR, "SP-2", "IDX-AL", "2026-12", 260)
    with pytest.raises(ValidationError, match="YYYY-MM"):
        surcharge.record_point(foundry, ACTOR, "SP-3", "IDX-AL", "2026-13", 260)


def test_fall_floored_unless_passed_through(foundry: Store) -> None:
    _index(foundry)
    surcharge.record_point(foundry, ACTOR, "SP-1", "IDX-AL", "2026-12", 228)
    assert surcharge.quote_surcharge(foundry, "IDX-AL", 1000)["surcharge_cents"] == 0
    passed = surcharge.quote_surcharge(foundry, "IDX-AL", 1000, pass_through_falls=True)
    assert passed["surcharge_cents"] == -12000


def test_quote_without_points_refused(foundry: Store) -> None:
    _index(foundry)
    with pytest.raises(ConflictError, match="no recorded points"):
        surcharge.quote_surcharge(foundry, "IDX-AL", 100)
    assert surcharge.surcharge_report(foundry)["without_points"] == ["IDX-AL"]


def test_surcharge_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _index(foundry)
    surcharge.record_point(foundry, ACTOR, "SP-1", "IDX-AL", "2026-12", 264)
    with restored(foundry, tmp_path) as fresh:
        quote = surcharge.quote_surcharge(fresh, "IDX-AL", 500)
        assert quote["surcharge_cents"] == 12000
        assert quote["period"] == "2026-12"
