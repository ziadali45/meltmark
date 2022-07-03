import json
from pathlib import Path

import pytest

from meltmark.cli import main
from meltmark.store import Store
from seed import seed_foundry


def run_json(db: Path, capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict]:
    code = main(["--db", str(db), "--json", *argv])
    out = capsys.readouterr().out
    return code, json.loads(out) if out.strip() else {}


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    path = tmp_path / "cli.db"
    store = Store(path)
    seed_foundry(store, melt_heat=True)
    store.close()
    return path


def test_mold_and_core_cli(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, mold = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "mold",
        "add",
        "--code",
        "M-1",
        "--order",
        "ORD-1",
        "--gating-kg",
        "8",
        "--riser-kg",
        "6",
    )
    assert code == 0
    assert mold["required_g"] == 64_000
    code, batch = run_json(
        db,
        capsys,
        "--actor",
        "sam",
        "core",
        "add",
        "--code",
        "C-1",
        "--mold",
        "M-1",
        "--core-box",
        "CB-1",
        "--quantity",
        "8",
        "--sand-kg",
        "40",
        "--binder-kg",
        "0.8",
        "--binder-kind",
        "resin",
    )
    assert code == 0
    assert batch["binder_g"] == 800
    code, totals = run_json(db, capsys, "core", "totals", "M-1")
    assert (code, totals["sand_g"]) == (0, 40_000)
    code, mold = run_json(db, capsys, "--actor", "sam", "mold", "allocate", "M-1", "--heat", "H-1")
    assert (code, mold["heat_code"]) == (0, "H-1")
    code, mold = run_json(
        db, capsys, "--actor", "sam", "mold", "transition", "M-1", "poured", "--poured-kg", "64.5"
    )
    assert (code, mold["status"], mold["poured_g"]) == (0, "poured", 64_500)
    code, listing = run_json(db, capsys, "mold", "list", "--status", "poured")
    assert [m["code"] for m in listing["molds"]] == ["M-1"]
    # Pouring again is a negative answer, not a crash.
    code = main(["--db", str(db), "--actor", "sam", "mold", "transition", "M-1", "poured"])
    assert code == 2  # poured mass missing
    capsys.readouterr()
