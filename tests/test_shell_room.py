"""Shell room: ready gated on layer target, prime coat first,
yield measured, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import shell_room
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _build(store: Store) -> None:
    shell_room.create_build(store, ACTOR, "SB-1", "PH-100", 2, pattern_code="PAT-1")


def test_ready_requires_target_layers(foundry: Store) -> None:
    _build(foundry)
    with pytest.raises(ConflictError, match="not ready"):
        shell_room.set_build_status(foundry, ACTOR, "SB-1", "ready")
    shell_room.add_layer(foundry, ACTOR, "SL-1", "SB-1", "prime", dried_minutes=120)
    build = shell_room.add_layer(foundry, ACTOR, "SL-2", "SB-1", "seal", dried_minutes=240)
    assert build["layers_remaining"] == 0
    assert build["total_dried_minutes"] == 360
    assert shell_room.set_build_status(foundry, ACTOR, "SB-1", "ready")["status"] == "ready"


def test_prime_coat_must_be_first(foundry: Store) -> None:
    _build(foundry)
    with pytest.raises(ConflictError, match="prime coat"):
        shell_room.add_layer(foundry, ACTOR, "SL-1", "SB-1", "backup")
    shell_room.add_layer(foundry, ACTOR, "SL-2", "SB-1", "prime")
    with pytest.raises(ConflictError, match="only the first"):
        shell_room.add_layer(foundry, ACTOR, "SL-3", "SB-1", "prime")


def test_scrapped_build_is_final(foundry: Store) -> None:
    _build(foundry)
    shell_room.set_build_status(foundry, ACTOR, "SB-1", "scrapped")
    with pytest.raises(ConflictError, match="layers closed"):
        shell_room.add_layer(foundry, ACTOR, "SL-1", "SB-1", "prime")
    with pytest.raises(ConflictError, match="status is final"):
        shell_room.set_build_status(foundry, ACTOR, "SB-1", "building")


def test_report_yield_and_short_builds(foundry: Store) -> None:
    _build(foundry)
    shell_room.create_build(foundry, ACTOR, "SB-2", "PH-200", 7)
    shell_room.add_layer(foundry, ACTOR, "SL-1", "SB-1", "prime")
    shell_room.add_layer(foundry, ACTOR, "SL-2", "SB-1", "seal")
    shell_room.set_build_status(foundry, ACTOR, "SB-1", "ready")
    shell_room.create_build(foundry, ACTOR, "SB-3", "PH-300", 7)
    shell_room.set_build_status(foundry, ACTOR, "SB-3", "scrapped")
    report = shell_room.shell_report(foundry)
    assert report["ready"] == 1
    assert report["scrapped"] == 1
    assert report["yield_bp"] == 5000
    assert [entry["code"] for entry in report["short_of_target"]] == ["SB-2"]


def test_shell_room_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _build(foundry)
    shell_room.add_layer(foundry, ACTOR, "SL-1", "SB-1", "prime", slurry="zircon")
    shell_room.add_layer(foundry, ACTOR, "SL-2", "SB-1", "seal")
    shell_room.set_build_status(foundry, ACTOR, "SB-1", "ready")
    with restored(foundry, tmp_path) as fresh:
        build = shell_room.get_build(fresh, "SB-1")
        assert build["status"] == "ready"
        assert build["layer_count"] == 2
        assert build["prime_layers"] == 1
