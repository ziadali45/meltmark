"""Steam traps: blow-through pricing, survey conditions,
repair payback, failure census and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import steam_traps
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _trap(store: Store, code: str = "ST-1", kind: str = "thermodynamic") -> None:
    steam_traps.create_trap(store, ACTOR, code, "Boiler house", kind, 5, 700)


def test_loss_scales_with_orifice_and_pressure() -> None:
    assert steam_traps.steam_loss_milli_kg_h(5, 700, "failed_open") == 35_000
    assert steam_traps.steam_loss_milli_kg_h(5, 700, "leaking") == 8_750
    assert steam_traps.steam_loss_milli_kg_h(5, 700, "ok") == 0
    assert steam_traps.steam_loss_milli_kg_h(5, 700, "failed_closed") == 0
    assert steam_traps.annual_loss_cents(35_000) == 840_000


def test_survey_prices_the_loss(foundry: Store) -> None:
    _trap(foundry)
    trap = steam_traps.record_survey(foundry, ACTOR, "SV-1", "ST-1", "failed_open")
    assert trap["latest_condition"] == "failed_open"
    assert trap["latest_loss_milli_kg_h"] == 35_000
    assert trap["annual_loss_cents"] == 840_000
    assert trap["failed"] is True
    trap = steam_traps.record_survey(foundry, ACTOR, "SV-2", "ST-1", "ok")
    assert trap["annual_loss_cents"] == 0
    assert trap["failed"] is False


def test_repair_payback_against_priced_loss(foundry: Store) -> None:
    _trap(foundry)
    steam_traps.record_survey(foundry, ACTOR, "SV-1", "ST-1", "failed_open")
    trap = steam_traps.record_repair(foundry, ACTOR, "RP-1", "ST-1", cost_cents=42_000)
    assert trap["payback_days"] == 18
    assert trap["repair_cost_cents"] == 42_000
    steam_traps.set_trap_status(foundry, ACTOR, "ST-1", "retired")
    with pytest.raises(ConflictError, match="is retired"):
        steam_traps.record_survey(foundry, ACTOR, "SV-9", "ST-1", "ok")
    with pytest.raises(ValidationError, match="kind must be one of"):
        steam_traps.create_trap(foundry, ACTOR, "ST-2", "Yard", "ball", 5, 700)


def test_report_failure_census(foundry: Store) -> None:
    _trap(foundry)
    _trap(foundry, "ST-2", "float")
    _trap(foundry, "ST-3", "float")
    steam_traps.record_survey(
        foundry, ACTOR, "SV-1", "ST-1", "failed_open", surveyed_on="2026-05-01"
    )
    steam_traps.record_survey(
        foundry, ACTOR, "SV-2", "ST-2", "failed_closed", surveyed_on="2026-05-01"
    )
    steam_traps.record_survey(foundry, ACTOR, "SV-3", "ST-3", "ok", surveyed_on="2024-01-01")
    report = steam_traps.report(foundry, as_of="2026-06-01")
    assert report["traps"] == 3
    assert report["failed"] == 2
    assert report["failure_rate_bp"] == 6666
    assert report["failed_open"] == ["ST-1"]
    assert report["failed_closed"] == ["ST-2"]
    assert report["annual_loss_cents"] == 840_000
    assert report["survey_stale"] == ["ST-3"]
    assert report["worst_losses"] == [{"code": "ST-1", "annual_loss_cents": 840_000}]
    kinds = {row["kind"]: row for row in report["by_kind"]}
    assert kinds["float"]["failure_rate_bp"] == 5000


def test_steam_trap_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _trap(foundry)
    steam_traps.record_survey(foundry, ACTOR, "SV-1", "ST-1", "leaking")
    with restored(foundry, tmp_path) as fresh:
        trap = steam_traps.get_trap(fresh, "ST-1")
        assert trap["latest_condition"] == "leaking"
        assert trap["surveys"][0]["steam_loss_milli_kg_h"] == 8_750
