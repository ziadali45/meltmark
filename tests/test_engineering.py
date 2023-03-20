"""Engineering change control: revisions block dead-revision orders,
changes need a second approver, impacts gate implementation."""

import pytest

from meltmark import engineering
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def test_revision_lifecycle_supersedes_previous(foundry: Store) -> None:
    engineering.register_revision(foundry, ACTOR, "REV-PH100-A", "PH-100", "A", "first issue")
    active = engineering.activate_revision(foundry, ACTOR, "REV-PH100-A", "2026-01-01")
    assert active["status"] == "active"
    assert engineering.current_revision(foundry, "PH-100", "2026-06-01")["revision"] == "A"
    engineering.register_revision(foundry, ACTOR, "REV-PH100-B", "PH-100", "B", "bore moved")
    engineering.activate_revision(foundry, ACTOR, "REV-PH100-B", "2026-07-01", "SN-5000")
    old = engineering.get_revision(foundry, "REV-PH100-A")
    assert (old["status"], old["effective_to"], old["superseded_by"]) == (
        "superseded",
        "2026-07-01",
        "B",
    )
    current = engineering.current_revision(foundry, "PH-100", "2026-07-02")
    assert current["revision"] == "B" and current["serial_cut_in"] == "SN-5000"
    with pytest.raises(ConflictError, match="not draft"):
        engineering.activate_revision(foundry, ACTOR, "REV-PH100-B")
