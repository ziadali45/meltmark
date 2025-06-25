"""Pattern racks: condition inspections, repairs, overdue loans
and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import pattern_racks
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _rack(store: Store) -> None:
    pattern_racks.register_rack(store, ACTOR, "PR-1", "Rack 1", 100)


def test_inspection_repair_needed(foundry: Store) -> None:
    _rack(foundry)
    result = pattern_racks.record_inspection(
        foundry, ACTOR, "PI-1", "PR-1", "PAT-1", "repair_needed"
    )
    assert result["recorded_inspection"]["condition"] == "repair_needed"
    assert result["repair_needed"] == ["PAT-1"]
    assert result["capacity_used_bp"] == 100


def test_repair_lifecycle(foundry: Store) -> None:
    _rack(foundry)
    pattern_racks.open_repair(foundry, ACTOR, "RP-1", "PR-1", "PAT-1")
    row = pattern_racks.set_repair_status(foundry, ACTOR, "RP-1", "done", cost_cents=15000)
    assert row["open_repairs"] == 0
    assert row["repair_cost_cents"] == 15000
    with pytest.raises(ConflictError, match="final"):
        pattern_racks.set_repair_status(foundry, ACTOR, "RP-1", "open")


def test_overdue_loan_reported(foundry: Store) -> None:
    _rack(foundry)
    pattern_racks.loan_pattern(
        foundry,
        ACTOR,
        "PL-1",
        "PR-1",
        "PAT-1",
        "moulding",
        "2026-12-10",
        loaned_on="2026-12-01",
    )
    report = pattern_racks.pattern_shop_report(foundry, "2026-12-20")
    assert report["overdue_loans"] == [{"rack": "PR-1", "loan": "PL-1"}]
    pattern_racks.return_pattern(foundry, ACTOR, "PL-1", "2026-12-21")
    report = pattern_racks.pattern_shop_report(foundry, "2026-12-22")
    assert report["loans_out"] == 0


def test_loan_due_before_loan_refused(foundry: Store) -> None:
    _rack(foundry)
    with pytest.raises(ValidationError, match="before the loan"):
        pattern_racks.loan_pattern(
            foundry,
            ACTOR,
            "PL-1",
            "PR-1",
            "PAT-1",
            "moulding",
            "2026-12-01",
            loaned_on="2026-12-10",
        )


def test_closed_rack_refuses_loans(foundry: Store) -> None:
    _rack(foundry)
    pattern_racks.set_rack_status(foundry, ACTOR, "PR-1", "closed")
    with pytest.raises(ConflictError, match="closed"):
        pattern_racks.loan_pattern(
            foundry,
            ACTOR,
            "PL-1",
            "PR-1",
            "PAT-1",
            "moulding",
            "2026-12-20",
            loaned_on="2026-12-01",
        )


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _rack(foundry)
    pattern_racks.record_inspection(foundry, ACTOR, "PI-1", "PR-1", "PAT-1", "good")
    pattern_racks.open_repair(foundry, ACTOR, "RP-1", "PR-1", "PAT-2", cost_cents=5000)
    pattern_racks.loan_pattern(
        foundry,
        ACTOR,
        "PL-1",
        "PR-1",
        "PAT-1",
        "moulding",
        "2026-12-20",
        loaned_on="2026-12-01",
    )
    with restored(foundry, tmp_path) as fresh:
        row = pattern_racks.rack(fresh, "PR-1", "2026-12-10")
        assert row["inspection_count"] == 1
        assert row["open_repairs"] == 1
        assert row["repair_cost_cents"] == 5000
        assert row["loans_out"] == 1
        assert row["overdue_loans"] == []
