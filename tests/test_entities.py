"""Entity spines: getter, status lister and child summaries
behave exactly as the hand-written register code did."""

import pytest

from meltmark import booths, entities, specs
from meltmark.errors import NotFoundError, ValidationError
from meltmark.store import Rows, Store


def _decorate(store: Store, rows: Rows) -> Rows:
    for row in rows:
        row["shouted"] = str(row["name"]).upper()
    return rows


def test_code_getter_fetches_and_decorates(store: Store) -> None:
    booths.create_booth(store, "sam", "PB-1", "North booth")
    get = entities.code_getter("paint_booths", "booth", _decorate)
    row = get(store, " pb-1 ")
    assert row["code"] == "PB-1"
    assert row["shouted"] == "NORTH BOOTH"


def test_code_getter_missing_row_is_typed(store: Store) -> None:
    get = entities.code_getter("paint_booths", "booth", _decorate)
    with pytest.raises(NotFoundError, match="booth not found: PB-9"):
        get(store, "PB-9")


def test_status_lister_filters_and_validates(store: Store) -> None:
    booths.create_booth(store, "sam", "PB-1", "North booth")
    booths.create_booth(store, "sam", "PB-2", "South booth")
    booths.set_booth_status(store, "sam", "PB-2", "maintenance")
    list_rows = entities.status_lister("paint_booths", specs.BOOTH_STATUSES, _decorate)
    assert [row["code"] for row in list_rows(store)] == ["PB-1", "PB-2"]
    assert [row["code"] for row in list_rows(store, "maintenance")] == ["PB-2"]
    with pytest.raises(ValidationError, match="status must be one of"):
        list_rows(store, "broken")


def test_summarise_children_latest_sums_and_last_date() -> None:
    row = {
        "changes": [
            {"cost_cents": 100, "changed_on": "2026-01-01", "verdict": "pass"},
            {"cost_cents": 250, "changed_on": "2026-02-01", "verdict": "watch"},
        ]
    }
    entities.summarise_children(
        row,
        "changes",
        count_as="changes_count",
        latest_fields={"latest_verdict": "verdict"},
        sum_fields={"total_cost_cents": "cost_cents"},
        last_on=("last_change_on", "changed_on"),
    )
    assert row["changes_count"] == 2
    assert row["latest_verdict"] == "watch"
    assert row["total_cost_cents"] == 350
    assert row["last_change_on"] == "2026-02-01"


def test_summarise_children_empty_is_zero_and_none() -> None:
    row: dict[str, object] = {"changes": []}
    entities.summarise_children(
        row,
        "changes",
        count_as="changes_count",
        latest_fields={"latest_verdict": "verdict"},
        sum_fields={"total_cost_cents": "cost_cents"},
        last_on=("last_change_on", "changed_on"),
    )
    assert row["changes_count"] == 0
    assert row["latest_verdict"] is None
    assert row["total_cost_cents"] == 0
    assert row["last_change_on"] is None
