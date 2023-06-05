"""Internal audit programme: scheduling, findings and independence."""

import pytest

from meltmark import internal_audit
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_auditor_independence(foundry: Store) -> None:
    with pytest.raises(ConflictError, match="own area"):
        internal_audit.schedule_audit(
            foundry, ACTOR, "IA-1", "melting", "Melt shop", "sam", "2026-12-20",
            auditee="Sam",
        )  # fmt: skip
    audit = internal_audit.schedule_audit(
        foundry, ACTOR, "IA-1", "melting", "Melt shop", "lee", "2026-12-20",
        auditee="sam", scope="charge to tap",
    )  # fmt: skip
    assert audit["status"] == "scheduled"
    assert audit["findings"] == []


def test_finding_action_rules(foundry: Store) -> None:
    internal_audit.schedule_audit(
        foundry, ACTOR, "IA-1", "inspection", "Final inspection", "lee", "2026-12-20"
    )
    internal_audit.start_audit(foundry, ACTOR, "IA-1")
    with pytest.raises(ValidationError, match="action, owner"):
        internal_audit.add_finding(
            foundry, ACTOR, "F-1", "IA-1", "major", "no calibration stickers"
        )
    finding = internal_audit.add_finding(
        foundry, ACTOR, "F-1", "IA-1", "major", "no calibration stickers",
        clause="7.1.5", action="label all gauges", owner="sam", due_on="2027-01-15",
    )  # fmt: skip
    assert finding["status"] == "action_agreed"
    assert finding["area"] == "inspection"
    positive = internal_audit.add_finding(
        foundry, ACTOR, "F-2", "IA-1", "positive", "traceability exemplary"
    )
    assert positive["status"] == "open"
