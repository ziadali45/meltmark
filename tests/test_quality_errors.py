"""Error paths across the quality-system modules: every refusal is
named, and no partial record lands."""

import pytest

from meltmark import complaints, internal_audit, lpa, msa, packaging, ppap
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_packaging_refusals(foundry: Store) -> None:
    with pytest.raises(ValidationError):
        packaging.create_pack_spec(foundry, ACTOR, "PS-1", "PH-100", "crate", 0)
    packaging.create_pack_spec(foundry, ACTOR, "PS-1", "PH-100", "crate", 20)
    with pytest.raises(ConflictError, match="exceeds pack spec"):
        packaging.pack_unit(foundry, ACTOR, "PU-1", "PS-1", 21, "LBL-1")
    packaging.pack_unit(foundry, ACTOR, "PU-1", "PS-1", 20, "LBL-1")
    with pytest.raises(ConflictError, match="label"):
        packaging.seal_unit(foundry, ACTOR, "PU-1")
    with pytest.raises(NotFoundError):
        packaging.get_packed_unit(foundry, "PU-404")


def test_audit_refusals(foundry: Store) -> None:
    with pytest.raises(ValidationError):
        internal_audit.schedule_audit(
            foundry, ACTOR, "IA-1", "not-an-area", "T", "lee", "2026-12-20"
        )
    internal_audit.schedule_audit(foundry, ACTOR, "IA-1", "melting", "Melt", "lee", "2026-12-20")
    with pytest.raises(ConflictError, match="record findings"):
        internal_audit.complete_audit(foundry, ACTOR, "IA-1")
    with pytest.raises(NotFoundError):
        internal_audit.get_finding(foundry, "F-404")


def test_msa_refusals(foundry: Store) -> None:
    msa.create_study(foundry, ACTOR, "MSA-1", "CAL-1", "bore", 200)
    with pytest.raises(ValidationError, match="two operators"):
        msa.analyse_study(foundry, ACTOR, "MSA-1")
    msa.record_reading(foundry, ACTOR, "R-1", "MSA-1", "P1", "sam", 1, 100)
    with pytest.raises(ValidationError, match="two operators"):
        msa.analyse_study(foundry, ACTOR, "MSA-1")


def test_ppap_refusals(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="level"):
        ppap.create_submission(foundry, ACTOR, "PPAP-1", "PH-100", "ACME", level=9)
    ppap.create_submission(foundry, ACTOR, "PPAP-1", "PH-100", "ACME", level=1)
    with pytest.raises(ConflictError, match="missing"):
        ppap.submit(foundry, ACTOR, "PPAP-1")
    with pytest.raises(ConflictError, match="not submitted"):
        ppap.disposition(foundry, ACTOR, "PPAP-1", "approved", "sqe")


def test_complaint_refusals(foundry: Store) -> None:
    complaints.raise_complaint(foundry, ACTOR, "CC-1", "ACME", "porosity")
    with pytest.raises(ValidationError, match="step"):
        complaints.advance_complaint(foundry, ACTOR, "CC-1", "open", "x")
    with pytest.raises(ConflictError, match="next step"):
        complaints.advance_complaint(foundry, ACTOR, "CC-1", "closed", "done")


def test_lpa_refusals(foundry: Store) -> None:
    with pytest.raises(ValidationError):
        lpa.record_check(foundry, ACTOR, "LPA-1", "chief", "melting", "lee")
    lpa.record_check(foundry, ACTOR, "LPA-1", "manager", "melting", "lee")
    with pytest.raises(ValidationError, match="correction"):
        lpa.record_item(foundry, ACTOR, "I-1", "LPA-1", "stickers?", "nonconforming")
