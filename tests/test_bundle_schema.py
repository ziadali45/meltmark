"""Bundle envelope schema: shape errors are refused before any
row is written, with the section named."""

import pytest

from meltmark.bundle_schema import validate_bundle_envelope
from meltmark.errors import ValidationError

KNOWN = {"alloys", "customers"}
SUPPORTED = (8, 9)


def test_valid_envelope_returns_sections() -> None:
    bundle = {"version": 9, "alloys": [{"code": "A1"}], "customers": []}
    sections = validate_bundle_envelope(bundle, KNOWN, SUPPORTED)
    assert sections == {"alloys": [{"code": "A1"}], "customers": []}


def test_missing_sections_are_simply_absent() -> None:
    assert validate_bundle_envelope({"version": 8}, KNOWN, SUPPORTED) == {}


def test_non_object_bundle_refused() -> None:
    with pytest.raises(ValidationError, match="bundle must be a JSON object"):
        validate_bundle_envelope([{"version": 9}], KNOWN, SUPPORTED)


def test_unknown_section_refused_by_name() -> None:
    with pytest.raises(ValidationError, match="unknown sections: \\['widgets'\\]"):
        validate_bundle_envelope({"version": 9, "widgets": []}, KNOWN, SUPPORTED)


def test_unsupported_version_refused() -> None:
    with pytest.raises(ValidationError, match="bundle version must be one of"):
        validate_bundle_envelope({"version": 7}, KNOWN, SUPPORTED)


def test_string_version_refused() -> None:
    with pytest.raises(ValidationError, match="bundle version must be one of"):
        validate_bundle_envelope({"version": "9"}, KNOWN, SUPPORTED)


def test_bool_version_refused() -> None:
    # True == 1 would pass a plain membership check against a
    # version tuple containing 1; it is not an integer version.
    with pytest.raises(ValidationError, match="bundle version must be one of"):
        validate_bundle_envelope({"version": True}, KNOWN, (1, 9))


def test_section_must_be_a_list() -> None:
    with pytest.raises(ValidationError, match=r"section alloys:.*must be of list type"):
        validate_bundle_envelope({"version": 9, "alloys": {"code": "A1"}}, KNOWN, SUPPORTED)


def test_row_must_be_an_object() -> None:
    bundle = {"version": 9, "alloys": [{"code": "A1"}, "A2"]}
    with pytest.raises(ValidationError, match=r"section alloys:.*must be of dict type"):
        validate_bundle_envelope(bundle, KNOWN, SUPPORTED)
