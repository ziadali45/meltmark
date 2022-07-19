import pytest

from meltmark import treatment, treatment_cycles
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_treatment


def _ready(store: Store) -> None:
    seed_treatment(store)
    treatment.schedule_cycle(
        store,
        ACTOR,
        "TC-1",
        "OVEN-1",
        "LOT-1",
        "normalizing",
        "2026-12-26T08:00:00+00:00",
        "2026-12-26T12:00:00+00:00",
        900,
        120,
        50_000,
    )


def test_cycle_lifecycle_and_certificate(store: Store) -> None:
    _ready(store)
    with pytest.raises(ConflictError, match="certificates need a completed cycle"):
        treatment_cycles.certificate(store, "TC-1")
    with pytest.raises(ConflictError, match="cannot complete"):
        treatment_cycles.complete_cycle(store, ACTOR, "TC-1", hardness_hb=210)
    running = treatment_cycles.start_cycle(store, ACTOR, "TC-1", at="2026-12-26T08:05:00+00:00")
    assert running["status"] == "running"
    with pytest.raises(ConflictError, match="has a running cycle"):
        treatment.set_unit_status(store, ACTOR, "OVEN-1", "maintenance")
    done = treatment_cycles.complete_cycle(
        store, ACTOR, "TC-1", hardness_hb=210, at="2026-12-26T11:35:00+00:00"
    )
    assert done["status"] == "completed"
    cert = treatment_cycles.certificate(store, "TC-1")
    assert cert["lot_code"] == "LOT-1"
    assert cert["alloy_code"] == "GJL250"
    assert cert["actual_minutes"] == 210
    assert cert["hardness_hb"] == 210
    assert cert["hardness_verdict"] == "in_spec"
    assert (cert["hardness_min_hb"], cert["hardness_max_hb"]) == (180, 240)


def _schedule_temper(store: Store, code: str) -> None:
    treatment.schedule_cycle(
        store,
        ACTOR,
        code,
        "OVEN-1",
        "LOT-1",
        "temper",
        "2026-12-26T13:00:00+00:00",
        "2026-12-26T15:00:00+00:00",
        550,
        60,
        50_000,
    )


def test_cycle_hardness_out_of_spec_and_cancel(store: Store) -> None:
    _ready(store)
    _schedule_temper(store, "TC-2")
    cancelled = treatment_cycles.cancel_cycle(store, ACTOR, "TC-2")
    assert cancelled["status"] == "cancelled"
    # The cancelled window is free again.
    _schedule_temper(store, "TC-3")
    treatment_cycles.start_cycle(store, ACTOR, "TC-1", at="2026-12-26T08:00:00+00:00")
    with pytest.raises(ValidationError, match="hardness must be"):
        treatment_cycles.complete_cycle(store, ACTOR, "TC-1", hardness_hb=0)
    with pytest.raises(ValidationError, match="before it started"):
        treatment_cycles.complete_cycle(
            store, ACTOR, "TC-1", hardness_hb=150, at="2026-12-26T07:00:00+00:00"
        )
    treatment_cycles.complete_cycle(
        store, ACTOR, "TC-1", hardness_hb=150, at="2026-12-26T11:00:00+00:00"
    )
    assert treatment_cycles.certificate(store, "TC-1")["hardness_verdict"] == "below_min"
