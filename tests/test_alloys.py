import pytest

from meltmark import alloys
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store


def seed(store: Store) -> None:
    alloys.create_alloy(store, "sam", "GJL250", "Grey iron 250", "iron", 1200, 1400)
    alloys.set_chemistry(store, "sam", "GJL250", "C", 320, 360, 340)
    alloys.set_chemistry(store, "sam", "GJL250", "Si", 180, 220, 200)
    alloys.set_chemistry(store, "sam", "GJL250", "Mn", 50, 90)


def test_create_and_chemistry(store: Store) -> None:
    seed(store)
    alloy = alloys.get_alloy(store, "gjl250")
    assert alloy["family"] == "iron"
    assert [(c["element"], c["min_bp"], c["max_bp"]) for c in alloy["chemistry"]] == [
        ("C", 320, 360),
        ("Mn", 50, 90),
        ("Si", 180, 220),
    ]
    audit = store.rows("SELECT action FROM audit ORDER BY id")
    assert [a["action"] for a in audit] == [
        "create",
        "set_chemistry",
        "set_chemistry",
        "set_chemistry",
    ]


def test_duplicate_and_validation(store: Store) -> None:
    seed(store)
    with pytest.raises(ConflictError, match="alloy code already exists"):
        alloys.create_alloy(store, "sam", "GJL250", "dup", "iron")
    with pytest.raises(ValidationError, match="family must be one of"):
        alloys.create_alloy(store, "sam", "X1", "x", "unobtainium")
    with pytest.raises(ValidationError, match="actor is required"):
        alloys.create_alloy(store, "", "X1", "x", "iron")
    with pytest.raises(ValidationError, match="pour temperature must not be below"):
        alloys.create_alloy(store, "sam", "X1", "x", "iron", 1400, 1200)
    with pytest.raises(NotFoundError, match="alloy not found: NOPE"):
        alloys.get_alloy(store, "NOPE")


def test_chemistry_rules(store: Store) -> None:
    seed(store)
    with pytest.raises(ValidationError, match="chemistry range must satisfy"):
        alloys.set_chemistry(store, "sam", "GJL250", "P", 90, 50)
    with pytest.raises(ValidationError, match="target 60 bp is outside"):
        alloys.set_chemistry(store, "sam", "GJL250", "P", 0, 50, 60)
    with pytest.raises(ValidationError, match="unknown element"):
        alloys.set_chemistry(store, "sam", "GJL250", "Xx", 0, 50)
    # Minimums summing past 100% describe an impossible melt.
    alloys.create_alloy(store, "sam", "BIG", "big", "steel")
    alloys.set_chemistry(store, "sam", "BIG", "Fe", 9000, 9900)
    with pytest.raises(ValidationError, match="minimums would sum"):
        alloys.set_chemistry(store, "sam", "BIG", "C", 1100, 1200)


def test_check_chemistry(store: Store) -> None:
    seed(store)
    ok = alloys.check_chemistry(store, "GJL250", {"c": 340, "SI": 200, "Mn": 70})
    assert ok["passed"] is True
    bad = alloys.check_chemistry(store, "GJL250", {"C": 300, "Si": 200})
    assert bad["passed"] is False
    verdicts = {r["element"]: r["verdict"] for r in bad["results"]}
    assert verdicts == {"C": "below_min", "Mn": "missing", "Si": "in_range"}


def test_retire_and_search_escapes_wildcards(store: Store) -> None:
    seed(store)
    alloys.create_alloy(store, "sam", "A356", "Aluminium 7% Si", "aluminium")
    assert [a["code"] for a in alloys.list_alloys(store, search="7%")] == ["A356"]
    assert alloys.list_alloys(store, search="_") == []
    alloys.set_status(store, "sam", "A356", "retired")
    with pytest.raises(ConflictError, match="is retired, not active"):
        alloys.require_alloy(store, "A356", active=True)
    with pytest.raises(ConflictError, match="already retired"):
        alloys.set_status(store, "sam", "A356", "retired")


def test_hardness_spec_and_verdict(store: Store) -> None:
    seed(store)
    alloy = alloys.get_alloy(store, "GJL250")
    assert alloys.hardness_verdict(alloy, 200) == "no_spec"
    alloy = alloys.set_hardness_spec(store, "sam", "GJL250", 180, 240)
    assert (alloy["hardness_min_hb"], alloy["hardness_max_hb"]) == (180, 240)
    assert alloys.hardness_verdict(alloy, 179) == "below_min"
    assert alloys.hardness_verdict(alloy, 210) == "in_spec"
    assert alloys.hardness_verdict(alloy, 241) == "above_max"
    with pytest.raises(ValidationError, match="hardness spec must satisfy"):
        alloys.set_hardness_spec(store, "sam", "GJL250", 240, 180)
