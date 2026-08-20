"""Shared foundry seed for production tests: one alloy, customer, pattern,
core box, furnace, confirmed order, and a charged heat. Seeding goes through
the domain creators so tests exercise the same rules as the CLI."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from meltmark import (
    alloys,
    customers,
    furnaces,
    heats,
    inspection_plans,
    inspections,
    ladles,
    lots,
    molds,
    orders,
    pouring,
    route,
    specs,
    tooling,
    treatment,
)
from meltmark.store import Store

ACTOR = "sam"


def raw_customer(store: Store) -> None:
    """One bare customer row (id 1, CUST-1) with foreign keys
    off, for analytics tests seeding recorded rows directly."""
    store.conn.execute("PRAGMA foreign_keys = OFF")
    store.conn.execute(
        "INSERT INTO customers (code, name, created_at) "
        "VALUES ('CUST-1', 'Acme', '2026-01-01T00:00:00+00:00')"
    )


def raw_second_customer(store: Store) -> None:
    """Second bare customer row (CUST-2) for two-customer
    analytics reports; call after raw_customer."""
    store.conn.execute(
        "INSERT INTO customers (code, name, created_at) "
        "VALUES ('CUST-2', 'Beta', '2026-01-01T00:00:00+00:00')"
    )


def raw_alloy(store: Store) -> None:
    """One bare alloy row (GJL250) for analytics tests seeding
    recorded rows directly."""
    store.conn.execute(
        "INSERT INTO alloys (code, name, family, created_at) "
        "VALUES ('GJL250', 'Grey iron', 'cast_iron', "
        "'2026-01-01T00:00:00+00:00')"
    )


def seed_foundry(store: Store, *, melt_heat: bool = False) -> None:
    alloys.create_alloy(store, ACTOR, "GJL250", "Grey iron 250", "iron", 1200, 1400)
    alloys.set_chemistry(store, ACTOR, "GJL250", "C", 320, 360, 340)
    customers.create_customer(store, ACTOR, "ACME", "Acme Castings", "ops@acme.example")
    tooling.create_tooling(
        store, ACTOR, "PAT-1", "pattern", "Housing pattern", alloy_code="GJL250", cavities=4
    )
    tooling.create_tooling(store, ACTOR, "CB-1", "core_box", "Housing core box", cavities=2)
    furnaces.create_furnace(store, ACTOR, "F1", "Induction 1", "induction", 1_000_000, 50)
    orders.create_order(
        store,
        ACTOR,
        "ORD-1",
        "ACME",
        "GJL250",
        "PH-100",
        40,
        12_500,
        4599,
        tooling_code="PAT-1",
    )
    orders.transition(store, ACTOR, "ORD-1", "confirmed")
    heats.create_heat(store, ACTOR, "H-1", "F1", "GJL250")
    heats.add_charge(store, ACTOR, "H-1", "pig_iron", "Pig iron", 800_000, 55)
    if melt_heat:
        heats.transition(store, ACTOR, "H-1", "melted")


def seed_poured_mold(store: Store) -> None:
    """Foundry plus mold M-1 (4 cavities) poured from heat H-1 via ladle L-1
    in pour P-1, ready for shakeout."""
    seed_foundry(store, melt_heat=True)
    ladles.create_ladle(store, ACTOR, "L-1", "Ladle 1", 500_000, lining_limit=20)
    ladles.record_preheat(store, ACTOR, "L-1", 900)
    molds.create_mold(store, ACTOR, "M-1", "ORD-1", gating_g=8_000, riser_g=6_000)
    molds.allocate_mold(store, ACTOR, "M-1", "H-1")
    pouring.start_pour(store, ACTOR, "P-1", "H-1", "L-1", temp_c=1420)
    pouring.pour_mold(store, ACTOR, "P-1", "M-1", temp_c=1410)
    pouring.complete_pour(store, ACTOR, "P-1", leftover_g=10_000)


def seed_lot(store: Store) -> None:
    """Poured mold M-1 shaken out as lot LOT-1 with 4 good castings."""
    seed_poured_mold(store)
    lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 4)


def seed_inspection_plan(store: Store) -> None:
    """Plan IP-1 for part PH-100: bore 49.90-50.10 mm, hardness 180-240 HB,
    and a pass/fail crack test."""
    inspection_plans.create_plan(store, ACTOR, "IP-1", "PH-100", "GJL250", sample_size=2)
    inspection_plans.add_check(store, ACTOR, "IP-1", "bore", "dimensional", 49_900, 50_100, 50_000)
    inspection_plans.add_check(store, ACTOR, "IP-1", "hardness", "hardness", 180, 240)
    inspection_plans.add_check(store, ACTOR, "IP-1", "crack test", "ndt")


def seed_treatment(store: Store) -> None:
    """Lot LOT-1, hardness spec set, and an available oven OVEN-1 ready to
    schedule cycles on."""
    seed_lot(store)
    alloys.set_hardness_spec(store, ACTOR, "GJL250", 180, 240)
    treatment.create_unit(store, ACTOR, "OVEN-1", "Oven 1", "oven", 2_000_000)


def schedule_cycle(
    store: Store,
    code: str = "TC-1",
    kind: str = "normalizing",
    start: str = "2026-12-26T08:00:00+00:00",
    end: str = "2026-12-26T12:00:00+00:00",
    peak_temp_c: int = 900,
    soak_minutes: int = 120,
) -> None:
    """Book a cycle on OVEN-1 for LOT-1 with a 50 kg load. Defaults are the
    standard normalizing cycle, 2026-12-26 08:00-12:00 UTC."""
    treatment.schedule_cycle(
        store,
        ACTOR,
        code,
        unit_code="OVEN-1",
        lot_code="LOT-1",
        kind=kind,
        planned_start=start,
        planned_end=end,
        peak_temp_c=peak_temp_c,
        soak_minutes=soak_minutes,
        load_g=50_000,
    )


def complete_route(store: Store, lot_code: str = "LOT-1", minutes: int = 60) -> None:
    """Run a lot through every remaining finishing step, an hour each."""
    for step in specs.ROUTE_STEPS[1:]:
        route.start_step(store, ACTOR, lot_code, step, at="2026-12-26T08:00:00+00:00")
        route.complete_step(
            store,
            ACTOR,
            lot_code,
            step,
            at="2026-12-26T09:00:00+00:00",
            duration_minutes=minutes,
        )


def seed_accepted_lot(store: Store) -> None:
    """Lot LOT-1 (4 good) route-complete with an accepted inspection,
    ready to ship against order ORD-1."""
    seed_lot(store)
    complete_route(store)
    seed_inspection_plan(store)
    inspections.open_inspection(store, ACTOR, "INSP-1", "LOT-1", "IP-1")
    inspections.record_result(store, ACTOR, "INSP-1", "bore", measured_value=50_000)
    inspections.record_result(store, ACTOR, "INSP-1", "hardness", measured_value=210)
    inspections.record_result(store, ACTOR, "INSP-1", "crack test", verdict="pass")
    inspections.decide(store, ACTOR, "INSP-1", "accepted")


def seed_rejected_inspection(store: Store) -> None:
    """Plan IP-1 plus inspection INSP-1 of LOT-1 rejected for an oversize
    bore (50.25 mm against a 50.10 mm maximum)."""
    seed_inspection_plan(store)
    inspections.open_inspection(store, ACTOR, "INSP-1", "LOT-1", "IP-1")
    inspections.record_result(store, ACTOR, "INSP-1", "bore", measured_value=50_250)
    inspections.record_result(store, ACTOR, "INSP-1", "hardness", measured_value=210)
    inspections.record_result(store, ACTOR, "INSP-1", "crack test", verdict="pass")
    inspections.decide(store, ACTOR, "INSP-1", "rejected", reason="bore oversize")


def bundle_round_trip(store: Store, tmp_path: Path) -> Store:
    """Export a bundle and import it into a fresh database, asserting a
    clean import. The caller closes the returned store."""
    from meltmark import exporting, transfer

    bundle = exporting.export_bundle(store)
    fresh = Store(tmp_path / "fresh.db")
    result = transfer.import_bundle(fresh, ACTOR, bundle)
    assert result["errors"] == [], result["errors"]
    return fresh


@contextmanager
def restored(store: Store, tmp_path: Path) -> Iterator[Store]:
    """Bundle round-trip as a context manager that always closes."""
    fresh = bundle_round_trip(store, tmp_path)
    try:
        yield fresh
    finally:
        fresh.close()
