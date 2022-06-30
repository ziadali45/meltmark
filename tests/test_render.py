import json

from meltmark.render import render


def test_text_rendering() -> None:
    payload = {"code": "GJL250", "chemistry": [], "passed": True, "note": None}
    text = render(payload, json_output=False)
    assert "chemistry: (none)" in text
    assert "passed: yes" in text
    assert "note: -" in text
    assert render([], json_output=False) == "(none)"
    assert render({"a": [{"b": 1}]}, json_output=False) == "a:\n  -\n    b: 1"


def test_json_rendering_is_exact() -> None:
    payload = {"b": 1, "a": [1, 2]}
    assert json.loads(render(payload, json_output=True)) == payload
