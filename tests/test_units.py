import pytest

from meltmark.errors import ValidationError
from meltmark.units import (
    clean_actor,
    clean_code,
    format_bp,
    format_cents,
    format_kg,
    format_kwh,
    like_pattern,
    parse_bp,
    parse_cents,
    parse_grams,
    parse_kwh,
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


def test_energy_is_exact_milli_kwh() -> None:
    assert parse_kwh("1250.375") == 1_250_375
    assert parse_kwh("0.001") == 1
    assert format_kwh(1_250_375) == "1250.375"
    assert format_kwh(-1500) == "-1.500"
    with pytest.raises(ValidationError, match=r"finer than 0\.001"):
        parse_kwh("1.0001")


def test_like_pattern_escapes_wildcards() -> None:
    assert like_pattern("50%_x\\") == "%50\\%\\_x\\\\%"
