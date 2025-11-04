"""Pattern-store climate: band verdicts, excursion and overdue
reporting, bundle round-trip."""

from pathlib import Path

from meltmark import climate
from meltmark.store import Store
from seed import ACTOR, restored


def _zone(store: Store) -> None:
    climate.create_zone(store, ACTOR, "PAT-1", "Pattern store")


def test_band_verdicts(foundry: Store) -> None:
    _zone(foundry)
    row = climate.record_reading(foundry, ACTOR, "R-1", "PAT-1", 5000, 18)
    assert row["latest_verdict"] == "in_band"
    row = climate.record_reading(foundry, ACTOR, "R-2", "PAT-1", 6400, 18)
    assert row["latest_verdict"] == "watch"
    row = climate.record_reading(foundry, ACTOR, "R-3", "PAT-1", 7500, 18)
    assert row["latest_verdict"] == "excursion"
    assert row["excursions"] == 1


def test_overdue_and_never_read(foundry: Store) -> None:
    _zone(foundry)
    climate.create_zone(foundry, ACTOR, "PAT-2", "Core store")
    climate.record_reading(foundry, ACTOR, "R-1", "PAT-1", 5000, 18, read_on="2026-12-01")
    report = climate.report(foundry, as_of="2026-12-20")
    assert report["overdue"][0]["code"] == "PAT-1"
    assert report["never_read"] == ["PAT-2"]


def test_climate_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _zone(foundry)
    climate.record_reading(foundry, ACTOR, "R-1", "PAT-1", 7500, 18, read_on="2026-12-21")
    with restored(foundry, tmp_path) as fresh:
        assert climate.get_zone(fresh, "PAT-1")["latest_verdict"] == "excursion"
