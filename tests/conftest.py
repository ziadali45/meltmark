from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from meltmark.store import Store
from seed import seed_foundry, seed_lot, seed_poured_mold, seed_treatment


@pytest.fixture()
def store(tmp_path: Path) -> Iterator[Store]:
    s = Store(tmp_path / "test.db")
    yield s
    s.close()


@pytest.fixture()
def foundry(store: Store) -> Store:
    seed_foundry(store)
    return store


@pytest.fixture()
def melted(store: Store) -> Store:
    seed_foundry(store, melt_heat=True)
    return store


@pytest.fixture()
def poured(store: Store) -> Store:
    seed_poured_mold(store)
    return store


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    return tmp_path / "cli.db"


def _seeded_db(tmp_path: Path, seed: Callable[[Store], None]) -> Path:
    path = tmp_path / "cli.db"
    store = Store(path)
    seed(store)
    store.close()
    return path


@pytest.fixture()
def poured_db(tmp_path: Path) -> Path:
    return _seeded_db(tmp_path, seed_poured_mold)


@pytest.fixture()
def lot_db(tmp_path: Path) -> Path:
    return _seeded_db(tmp_path, seed_lot)


@pytest.fixture()
def treatment_db(tmp_path: Path) -> Path:
    return _seeded_db(tmp_path, seed_treatment)


@pytest.fixture()
def melted_db(tmp_path: Path) -> Path:
    return _seeded_db(tmp_path, lambda store: seed_foundry(store, melt_heat=True))
