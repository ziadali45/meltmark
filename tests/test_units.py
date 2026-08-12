import pytest

from meltmark.errors import ValidationError
from meltmark.units import (
    bp_amount,
    clean_actor,
    clean_code,
    clean_part_number,
    clean_period,
    decorate_interval_tests,
    format_bp,
    format_cents,
    format_kg,
    format_kwh,
    like_pattern,
    parse_bp,
    parse_cents,
    parse_date,
    parse_deci_kpa,
    parse_grams,
    parse_kwh,
    parse_micrometres,
    parse_milli,
    parse_moment,
    parse_tenths,
    split_largest_remainder,
)


def test_parse_cents_exact() -> None:
    assert parse_cents("12.34") == 1234
    assert parse_cents("0.01") == 1
    assert parse_cents("-5") == -500
    assert parse_cents(" 7.5 ") == 750


@pytest.mark.parametrize("bad", ["1.234", "abc", "", "NaN", "inf", "1,000.00"])
def test_parse_cents_refuses(bad: str) -> None:
    with pytest.raises(ValidationError, match="amount"):
        parse_cents(bad)


def test_format_cents() -> None:
    assert format_cents(1234) == "12.34"
    assert format_cents(-5) == "-0.05"
    assert format_cents(0) == "0.00"


def test_mass_and_percent() -> None:
    assert parse_grams("1250.5") == 1_250_500
    assert format_kg(1_250_500) == "1250.500"
    assert parse_bp("3.25") == 325
    assert format_bp(325) == "3.25"
    with pytest.raises(ValidationError, match="sub-gram"):
        parse_grams("0.0001")
    with pytest.raises(ValidationError, match="finer than"):
        parse_bp("3.251")


def test_codes_and_actor() -> None:
    assert clean_code(" gjl250 ") == "GJL250"
    with pytest.raises(ValidationError, match="must not contain whitespace"):
        clean_code("has space")
    with pytest.raises(ValidationError, match="actor is required"):
        clean_actor("  ")
    with pytest.raises(ValidationError, match="actor is required"):
        clean_actor(None)
    assert clean_actor(" sam ") == "sam"
    assert clean_part_number(" PH-100 ") == "PH-100"
    with pytest.raises(ValidationError, match="part number must not be blank"):
        clean_part_number("  ")


def test_energy_is_exact_milli_kwh() -> None:
    assert parse_kwh("1250.375") == 1_250_375
    assert parse_kwh("0.001") == 1
    assert format_kwh(1_250_375) == "1250.375"
    assert format_kwh(-1500) == "-1.500"
    with pytest.raises(ValidationError, match=r"finer than 0\.001"):
        parse_kwh("1.0001")


def test_like_pattern_escapes_wildcards() -> None:
    assert like_pattern("50%_x\\") == "%50\\%\\_x\\\\%"


def test_split_largest_remainder_is_exact_and_deterministic() -> None:
    assert split_largest_remainder(100, [1, 1, 1]) == [34, 33, 33]
    assert split_largest_remainder(101, [50, 25, 25]) == [51, 25, 25]
    assert split_largest_remainder(7, [0, 3, 4]) == [0, 3, 4]
    assert split_largest_remainder(0, [5, 5]) == [0, 0]
    for total in range(50):
        assert sum(split_largest_remainder(total, [7, 11, 13])) == total
    with pytest.raises(ValidationError, match="weights"):
        split_largest_remainder(10, [0, 0])
    with pytest.raises(ValidationError, match="negative"):
        split_largest_remainder(-1, [1])


def test_bp_amount_rounds_half_up() -> None:
    assert bp_amount(10_000, 2_000) == 2_000
    assert bp_amount(333, 1_500) == 50  # 49.95 -> 50
    assert bp_amount(50, 1_000) == 5
    assert bp_amount(5, 1_000) == 1  # exactly half a cent rounds up
    assert bp_amount(4, 1_000) == 0
    with pytest.raises(ValidationError, match="basis points"):
        bp_amount(100, -1)


def test_decorate_interval_tests_derives_due_state() -> None:
    rows = [
        {
            "test_interval_days": 30,
            "tests": [
                {"tested_on": "2026-11-01", "verdict": "watch"},
                {"tested_on": "2026-12-01", "verdict": "pass"},
            ],
        },
        {"test_interval_days": 90, "tests": []},
    ]
    decorated = decorate_interval_tests(rows, include_latest_on=True)
    assert decorated[0]["test_count"] == 2
    assert decorated[0]["latest_verdict"] == "pass"
    assert decorated[0]["latest_tested_on"] == "2026-12-01"
    assert decorated[0]["next_test_due_on"] == "2026-12-31"
    assert decorated[1]["test_count"] == 0
    assert decorated[1]["latest_verdict"] is None
    assert decorated[1]["next_test_due_on"] is None


def test_precision_guards() -> None:
    assert parse_micrometres("50.10") == 50_100
    with pytest.raises(ValidationError, match="sub-micrometre"):
        parse_micrometres("50.0001")
    assert parse_deci_kpa("115.0") == 1150
    with pytest.raises(ValidationError, match="green strength is finer"):
        parse_deci_kpa("115.05")
    assert parse_tenths("1250.5", "voltage") == 12_505
    with pytest.raises(ValidationError, match="voltage is finer"):
        parse_tenths("1250.55", "voltage")
    assert parse_milli("3400.125", "reading") == 3_400_125
    with pytest.raises(ValidationError, match="reading is finer"):
        parse_milli("3400.1255", "reading")


def test_code_and_period_guards() -> None:
    with pytest.raises(ValidationError, match="must not be blank"):
        clean_code("   ")
    with pytest.raises(ValidationError, match="too long"):
        clean_code("X" * 65)
    assert clean_period("2027-02") == "2027-02"
    for bad in ("2027-2", "2027-13", "year-month", "2027/02"):
        with pytest.raises(ValidationError, match="YYYY-MM"):
            clean_period(bad)
    with pytest.raises(ValidationError, match="ISO timestamp"):
        parse_moment("not-a-moment", "taken at")
    parsed = parse_moment("2027-01-10T08:00:00+00:00", "taken at")
    assert parsed.year == 2027


def test_parse_date_refuses_timestamps() -> None:
    assert parse_date("2026-12-25", "due date").isoformat() == "2026-12-25"
    for bad in ("2026-12-25T08:00:00+00:00", "25/12/2026", "2026-13-01", ""):
        with pytest.raises(ValidationError, match="YYYY-MM-DD"):
            parse_date(bad, "due date")
