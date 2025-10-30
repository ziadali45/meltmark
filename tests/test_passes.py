"""Site passes: induction gate for contractors, expiry refusal,
overstay reporting, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import passes
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def test_contractor_needs_induction(foundry: Store) -> None:
    passes.issue_pass(foundry, ACTOR, "PASS-1", "contractor", "Jo Bloggs", "2027-01-31")
    with pytest.raises(ConflictError, match="no induction"):
        passes.sign_in(foundry, ACTOR, "E-1", "PASS-1", event_on="2026-12-26")
    assert passes.report(foundry)["uninducted_contractors"] == ["PASS-1"]


def test_sign_in_out_and_overstay(foundry: Store) -> None:
    passes.issue_pass(foundry, ACTOR, "PASS-1", "visitor", "Jo Bloggs", "2026-12-31")
    row = passes.sign_in(foundry, ACTOR, "E-1", "PASS-1", event_on="2026-12-26")
    assert row["status"] == "on_site"
    assert passes.report(foundry, as_of="2027-01-02")["overstays"][0]["code"] == "PASS-1"
    row = passes.sign_out(foundry, ACTOR, "E-2", "PASS-1", event_on="2027-01-02")
    assert row["status"] == "left"


def test_expired_pass_refused(foundry: Store) -> None:
    passes.issue_pass(foundry, ACTOR, "PASS-1", "visitor", "Jo Bloggs", "2026-12-01")
    with pytest.raises(ConflictError, match="expired"):
        passes.sign_in(foundry, ACTOR, "E-1", "PASS-1", event_on="2026-12-26")


def test_passes_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    passes.issue_pass(
        foundry,
        ACTOR,
        "PASS-1",
        "contractor",
        "Jo Bloggs",
        "2027-01-31",
        induction_on="2026-12-01",
    )
    passes.sign_in(foundry, ACTOR, "E-1", "PASS-1", event_on="2026-12-26")
    with restored(foundry, tmp_path) as fresh:
        row = passes.get_pass(fresh, "PASS-1")
        assert row["status"] == "on_site"
        assert row["visits"] == 1
