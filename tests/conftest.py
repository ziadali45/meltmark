from collections.abc import Iterator
from pathlib import Path

import pytest

from meltmark.store import Store
from seed import seed_foundry, seed_poured_mold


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
