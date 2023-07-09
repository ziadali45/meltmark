"""Layered process audits."""

import pytest

from meltmark import lpa
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_lpa_check_and_report(foundry: Store) -> None:
    check = lpa.record_check(
        foundry, ACTOR, "LPA-1", "supervisor", "melting", "lee",
        checked_on="2026-12-24",
    )  # fmt: skip
    assert check["items"] == []
    lpa.record_item(
        foundry, ACTOR, "I-1", "LPA-1", "charge dried before melting?",
        "conforming",
    )  # fmt: skip
    with pytest.raises(ValidationError, match="correction"):
        lpa.record_item(
            foundry, ACTOR, "I-2", "LPA-1", "pyrometer sticker in date?",
            "nonconforming",
        )  # fmt: skip
    done = lpa.record_item(
        foundry, ACTOR, "I-2", "LPA-1", "pyrometer sticker in date?",
        "nonconforming", correction="swapped for calibrated spare",
    )  # fmt: skip
    assert done["conformance_bp"] == 5000
    report = lpa.lpa_report(foundry, "2026-12-25")
    assert report["checks_last_30_days_by_layer"]["supervisor"] == 1
    assert "executive" in report["layers_without_recent_check"]
    assert report["nonconforming_items"] == ["I-2"]
