import pytest

from meltmark import inspection_plans
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_plan_with_checks(foundry: Store) -> None:
    plan = inspection_plans.create_plan(
        foundry, ACTOR, "IP-1", "PH-100", "GJL250", revision=2, sample_size=5
    )
    assert plan["alloy_code"] == "GJL250"
    assert plan["checks"] == []
    # Bore diameter 50.00 mm nominal, +/- 0.10 mm, in micrometres.
    inspection_plans.add_check(
        foundry, ACTOR, "IP-1", "bore", "dimensional", 49_900, 50_100, 50_000
    )
    inspection_plans.add_check(foundry, ACTOR, "IP-1", "hardness", "hardness", 180, 240)
    plan = inspection_plans.add_check(foundry, ACTOR, "IP-1", "crack test", "ndt")
    assert [c["name"] for c in plan["checks"]] == ["bore", "hardness", "crack test"]
    assert plan["checks"][0]["nominal_value"] == 50_000
    assert plan["checks"][2]["min_value"] is None
    listed = inspection_plans.list_plans(foundry, part_number="PH-100")
    assert [(p["code"], p["check_count"]) for p in listed] == [("IP-1", 3)]


def test_plan_and_check_validation(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="sample size"):
        inspection_plans.create_plan(foundry, ACTOR, "IP-1", "PH-100", "GJL250", sample_size=0)
    inspection_plans.create_plan(foundry, ACTOR, "IP-1", "PH-100", "GJL250")
    with pytest.raises(ConflictError, match="exists: IP-1"):
        inspection_plans.create_plan(foundry, ACTOR, "IP-1", "PH-100", "GJL250")
    with pytest.raises(ValidationError, match="needs both min and max"):
        inspection_plans.add_check(foundry, ACTOR, "IP-1", "bore", "dimensional", 49_900)
    with pytest.raises(ValidationError, match="exceeds max"):
        inspection_plans.add_check(foundry, ACTOR, "IP-1", "bore", "dimensional", 50_100, 49_900)
    with pytest.raises(ValidationError, match="outside its limits"):
        inspection_plans.add_check(
            foundry, ACTOR, "IP-1", "bore", "dimensional", 49_900, 50_100, 51_000
        )
    with pytest.raises(ValidationError, match="pass/fail"):
        inspection_plans.add_check(foundry, ACTOR, "IP-1", "surface", "visual", 1, 2)
    with pytest.raises(ValidationError, match=r"1\.\.1000"):
        inspection_plans.add_check(foundry, ACTOR, "IP-1", "hardness", "hardness", 0, 240)
    inspection_plans.add_check(foundry, ACTOR, "IP-1", "bore", "dimensional", 49_900, 50_100)
    with pytest.raises(ConflictError, match="plan check code already exists: bore"):
        inspection_plans.add_check(foundry, ACTOR, "IP-1", "bore", "dimensional", 1, 2)
    inspection_plans.set_plan_status(foundry, ACTOR, "IP-1", "retired")
    with pytest.raises(ConflictError, match="checks are frozen"):
        inspection_plans.add_check(foundry, ACTOR, "IP-1", "face", "visual")
    with pytest.raises(ConflictError, match="already retired"):
        inspection_plans.set_plan_status(foundry, ACTOR, "IP-1", "retired")
