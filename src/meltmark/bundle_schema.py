"""Bundle envelope validation against a declared schema.

Field-level checks stay in bundle_rows, where each section's
recorded-state rules live. This module owns the envelope shape,
declared as a Cerberus schema built from the closed section
list: an integer version plus named sections, each a list of
row objects. Anything else is refused before a single row is
written, with the schema errors named by section so an
operator can find the offending part of the bundle."""

from typing import Any

from cerberus import Validator

from meltmark.errors import ValidationError


def _envelope_schema(known_sections: set[str]) -> dict[str, Any]:
    """The declared envelope schema: version plus one row-list
    rule per known section. Unknown sections are refused by
    the caller before the schema runs, so the schema stays
    closed by construction."""
    schema: dict[str, Any] = {"version": {"type": "integer", "required": True}}
    for section in sorted(known_sections):
        schema[section] = {"type": "list", "schema": {"type": "dict"}}
    return schema


def validate_bundle_envelope(
    bundle: Any, known_sections: set[str], supported_versions: tuple[int, ...]
) -> dict[str, list[dict[str, Any]]]:
    """Validate a bundle envelope against the declared schema
    and the closed section list, returning its sections.
    Unknown sections and unsupported versions keep their
    established error wording; shape errors come from the
    schema, named by section and row index."""
    if not isinstance(bundle, dict):
        raise ValidationError("bundle must be a JSON object")
    unknown = set(bundle) - {"version", *known_sections}
    if unknown:
        raise ValidationError(f"bundle has unknown sections: {sorted(unknown)}")
    version = bundle.get("version")
    # bool is an int subclass; a JSON true is not a version,
    # and True == 1 would pass a plain membership check.
    if isinstance(version, bool) or version not in supported_versions:
        raise ValidationError(
            f"bundle version must be one of {supported_versions}, got {version!r}"
        )
    validator = Validator(_envelope_schema(known_sections))
    if not validator.validate(bundle):
        problems = "; ".join(
            f"bundle section {section}: {errors}"
            for section, errors in sorted(validator.errors.items())
        )
        raise ValidationError(f"bundle envelope is invalid: {problems}")
    return {name: rows for name, rows in bundle.items() if name != "version"}
