import pytest

from meltmark import count_adjust, count_trend, cycle_counts, materials
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _closed_session(store: Store, code: str, on: str, counted: int) -> None:
    cycle_counts.create_session(store, ACTOR, code, "material", on)
    count_adjust.record_count(store, "lee", code, "ML-1", counted)
    if counted != 500_000:
        count_adjust.investigate(store, "lee", code, "ML-1", "bay spillage")
        count_adjust.accept_line(store, ACTOR, code, "ML-1", "pat")
    count_adjust.close_session(store, ACTOR, code)


def _stocked(store: Store) -> None:
    seed_foundry(store)
    materials.create_lot(
        store, ACTOR, "ML-1", "pig_iron", "Supplier", 500_000, cost_cents_per_kg=55
    )
    _closed_session(store, "CC-1", "2026-12-01", 498_500)
    _closed_session(store, "CC-2", "2026-12-08", 499_000)
    _closed_session(store, "CC-3", "2026-12-15", 500_000)


def test_session_series_accuracy_change(store: Store) -> None:
    _stocked(store)
    result = count_trend.session_series(store)
    assert result["session_count"] == 3
    assert [row["session_code"] for row in result["sessions"]] == ["CC-1", "CC-2", "CC-3"]
    assert [row["accuracy_bp"] for row in result["sessions"]] == [0, 0, 10_000]
    assert result["accuracy_change_bp"] == 10_000
    assert result["latest_accuracy_bp"] == 10_000
    assert result["sessions"][0]["net_variance"] == -1_500
    assert result["sessions"][0]["abs_variance"] == 1_500
    material_only = count_trend.session_series(store, kind="material")
    assert material_only["session_count"] == 3
    tooling_only = count_trend.session_series(store, kind="tooling")
    assert tooling_only["session_count"] == 0
    assert tooling_only["accuracy_change_bp"] is None
    assert tooling_only["latest_accuracy_bp"] is None


def test_repeat_offenders_across_sessions(store: Store) -> None:
    _stocked(store)
    result = count_trend.repeat_offenders(store)
    assert result["offender_count"] == 1
    offender = result["offenders"][0]
    assert offender["item_kind"] == "material_lot"
    assert offender["item_code"] == "ML-1"
    assert offender["sessions"] == 2
    assert offender["abs_variance"] == 2_500
    assert offender["net_variance"] == -2_500
    assert offender["last_varied_on"] == "2026-12-08"
    strict = count_trend.repeat_offenders(store, min_sessions=3)
    assert strict["offender_count"] == 0
    with pytest.raises(ValidationError, match="min sessions"):
        count_trend.repeat_offenders(store, min_sessions=0)


def test_shrinkage_direction_by_kind(store: Store) -> None:
    _stocked(store)
    result = count_trend.shrinkage(store)
    assert len(result["by_item_kind"]) == 1
    row = result["by_item_kind"][0]
    assert row["item_kind"] == "material_lot"
    assert row["counted_lines"] == 3
    assert row["net_variance"] == -2_500
    assert row["short_lines"] == 2
    assert row["over_lines"] == 0
    assert row["direction"] == "shrinkage"
