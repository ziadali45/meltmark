"""Output formatting only. Derivations live in the domain layer; renderers
never compute domain values."""

import json
from typing import Any


def render(payload: Any, json_output: bool) -> str:
    if json_output:
        return json.dumps(payload, indent=2, sort_keys=True)
    return _text(payload)


def _text(payload: Any, indent: int = 0) -> str:
    pad = "  " * indent
    if isinstance(payload, dict):
        lines = []
        for key in sorted(payload):
            value = payload[key]
            if isinstance(value, (dict, list)) and value:
                lines.append(f"{pad}{key}:")
                lines.append(_text(value, indent + 1))
            elif isinstance(value, (dict, list)):
                lines.append(f"{pad}{key}: (none)")
            else:
                lines.append(f"{pad}{key}: {_scalar(value)}")
        return "\n".join(lines)
    if isinstance(payload, list):
        if not payload:
            return f"{pad}(none)"
        return "\n".join(
            f"{pad}- {_text(item, indent + 1).strip()}"
            if not isinstance(item, dict)
            else f"{pad}-\n{_text(item, indent + 1)}"
            for item in payload
        )
    return f"{pad}{_scalar(payload)}"


def _scalar(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)
