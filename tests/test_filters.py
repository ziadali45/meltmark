"""Ceramic filters: stock lifecycle, single-pour use and
the verdict report."""

from pathlib import Path

import pytest

from meltmark import filters
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def test_filter_single_pour_lifecycle(foundry: Store) -> None:
    filters.create_filter(
        foundry, ACTOR, "CF-1", "silicon_carbide", 20, 100, batch="B-7", cost_cents=850
    )
    filters.set_filter_status(foundry, ACTOR, "CF-1", "issued")
    ceramic = filters.record_use(foundry, ACTOR, "USE-1", "CF-1", "H-1", 420, "clean")
    assert ceramic["status"] == "used"
    assert ceramic["metal_kg_total"] == 420
    assert ceramic["latest_verdict"] == "clean"
    with pytest.raises(ValidationError, match="cannot return"):
        filters.set_filter_status(foundry, ACTOR, "CF-1", "in_stock")
    with pytest.raises(ValidationError, match="is used"):
        filters.record_use(foundry, ACTOR, "USE-2", "CF-1", "H-2", 100, "clean")


def test_report_verdicts_and_problem_batches(foundry: Store) -> None:
    filters.create_filter(foundry, ACTOR, "CF-1", "alumina", 10, 75, batch="B-1")
    filters.create_filter(foundry, ACTOR, "CF-2", "alumina", 10, 75, batch="B-2")
    filters.create_filter(foundry, ACTOR, "CF-3", "zirconia", 30, 100, batch="B-2")
    filters.record_use(foundry, ACTOR, "USE-1", "CF-1", "H-1", 300, "loaded")
    filters.record_use(foundry, ACTOR, "USE-2", "CF-2", "H-1", 280, "choked")
    report = filters.report(foundry)
    assert report["filters"] == 3
    assert report["by_status"]["in_stock"] == 1
    assert report["verdicts"]["choked"] == 1
    assert report["problem_batches"] == ["B-2"]
    assert report["metal_kg_total"] == 580
    assert report["by_material"]["alumina"]["problem_bp"] == 5000


def test_filters_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    filters.create_filter(foundry, ACTOR, "CF-1", "silicon_carbide", 20, 100, batch="B-7")
    filters.record_use(foundry, ACTOR, "USE-1", "CF-1", "H-1", 420, "clean")
    with restored(foundry, tmp_path) as fresh:
        ceramic = filters.get_filter(fresh, "CF-1")
        assert ceramic["status"] == "used"
        assert ceramic["metal_kg_total"] == 420
