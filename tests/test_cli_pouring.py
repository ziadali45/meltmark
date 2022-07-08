from pathlib import Path

import pytest

from cliutil import run_json
from meltmark import molds
from meltmark.store import Store
from seed import ACTOR, seed_foundry


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    path = tmp_path / "cli.db"
    store = Store(path)
    seed_foundry(store, melt_heat=True)
    molds.create_mold(store, ACTOR, "M-1", "ORD-1", gating_g=8_000, riser_g=6_000)
    molds.allocate_mold(store, ACTOR, "M-1", "H-1")
    store.close()
    return path


def test_ladle_pour_returns_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, ladle = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "ladle",
        "add",
        "--code",
        "L-1",
        "--name",
        "Ladle 1",
        "--capacity-kg",
        "500",
        "--lining-limit",
        "20",
    )
    assert (code, ladle["capacity_g"]) == (0, 500_000)
    code, _ = run_json(db, capsys, "--actor", "sam", "ladle", "preheat", "L-1", "--temp-c", "900")
    assert code == 0
    code, pour = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "pour",
        "start",
        "--code",
        "P-1",
        "--heat",
        "H-1",
        "--ladle",
        "L-1",
        "--temp-c",
        "1420",
    )
    assert (code, pour["status"]) == (0, "open")
    code, pour = run_json(
        db, capsys, "--actor", "sam", "pour", "mold", "P-1", "--mold", "M-1", "--temp-c", "1410"
    )
    assert (code, pour["poured_into_molds_g"]) == (0, 64_000)
    code, pour = run_json(
        db, capsys, "--actor", "sam", "pour", "complete", "P-1", "--leftover-kg", "30"
    )
    assert (code, pour["leftover_g"]) == (0, 30_000)
    code, listing = run_json(db, capsys, "returns", "list")
    assert listing["returns"][0]["available_g"] == 30_000
    code, ladles = run_json(db, capsys, "ladle", "list")
    assert ladles["ladles"][0]["lining_heats"] == 1
