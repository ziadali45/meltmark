"""Direct tests for the shared status-transition spine: vocabulary
validation, no-op and final-status refusal, audit detail, and the
declared setter shape catalogue modules build on."""

import pytest

from meltmark import alloys, specs, transitions
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_status_setter_moves_and_audits(foundry: Store) -> None:
    setter = transitions.status_setter(
        "alloy", "alloys", "alloy", alloys.get_alloy, specs.ALLOY_STATUSES
    )
    moved = setter(foundry, ACTOR, "GJL250", "retired")
    assert moved["status"] == "retired"
    audit = foundry.one(
        "SELECT action, detail FROM audit WHERE entity = 'alloy' "
        "AND entity_code = 'GJL250' ORDER BY id DESC"
    )
    assert audit is not None
    assert audit["action"] == "set_status"
    assert audit["detail"] == "status=retired"


def test_status_setter_refuses_unknown_status(foundry: Store) -> None:
    setter = transitions.status_setter(
        "alloy", "alloys", "alloy", alloys.get_alloy, specs.ALLOY_STATUSES
    )
    with pytest.raises(ValidationError, match="status"):
        setter(foundry, ACTOR, "GJL250", "melted")
    assert alloys.get_alloy(foundry, "GJL250")["status"] == "active"


def test_change_status_refuses_noop(foundry: Store) -> None:
    with pytest.raises(ConflictError, match="already active"):
        transitions.change_status(
            foundry,
            ACTOR,
            "alloy",
            "GJL250",
            "alloys",
            "alloy",
            alloys.get_alloy,
            "active",
        )


def test_change_status_refuses_final(foundry: Store) -> None:
    alloys.set_status(foundry, ACTOR, "GJL250", "retired")
    with pytest.raises(ConflictError, match="is retired"):
        transitions.change_status(
            foundry,
            ACTOR,
            "alloy",
            "GJL250",
            "alloys",
            "alloy",
            alloys.get_alloy,
            "active",
            final=("retired",),
        )
    assert alloys.get_alloy(foundry, "GJL250")["status"] == "retired"


def test_change_status_missing_row(foundry: Store) -> None:
    with pytest.raises(NotFoundError, match="NOPE"):
        transitions.change_status(
            foundry,
            ACTOR,
            "alloy",
            "NOPE",
            "alloys",
            "alloy",
            alloys.get_alloy,
            "retired",
        )


def test_detail_is_status_variant(foundry: Store) -> None:
    setter = transitions.status_setter(
        "alloy",
        "alloys",
        "alloy",
        alloys.get_alloy,
        specs.ALLOY_STATUSES,
        detail_is_status=True,
    )
    setter(foundry, ACTOR, "GJL250", "retired")
    audit = foundry.one(
        "SELECT detail FROM audit WHERE entity = 'alloy' "
        "AND entity_code = 'GJL250' ORDER BY id DESC"
    )
    assert audit is not None
    assert audit["detail"] == "retired"
