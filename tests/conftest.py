import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from meltmark.store import Store
from seed import seed_foundry, seed_lot, seed_poured_mold, seed_treatment


@pytest.fixture(scope="session")
def _template_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One fully migrated empty database per test session.

    Applying every migration to a fresh file is the suite's
    dominant cost; each test instead copies this template and
    opens the copy, so isolation is unchanged and migration
    behaviour itself is still exercised here and in the store
    tests that open fresh paths directly."""
    path = tmp_path_factory.mktemp("template") / "template.db"
    Store(path).close()
    return path


def _fresh_store(template: Path, path: Path) -> Store:
    shutil.copyfile(template, path)
    return Store(path)


@pytest.fixture()
def store(tmp_path: Path, _template_db: Path) -> Iterator[Store]:
    s = _fresh_store(_template_db, tmp_path / "test.db")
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


def _seeded_db(template: Path, tmp_path: Path, seed: Callable[[Store], None]) -> Path:
    path = tmp_path / "cli.db"
    store = _fresh_store(template, path)
    seed(store)
    store.close()
    return path


@pytest.fixture()
def poured_db(tmp_path: Path, _template_db: Path) -> Path:
    return _seeded_db(_template_db, tmp_path, seed_poured_mold)


@pytest.fixture()
def lot_db(tmp_path: Path, _template_db: Path) -> Path:
    return _seeded_db(_template_db, tmp_path, seed_lot)


@pytest.fixture()
def treatment_db(tmp_path: Path, _template_db: Path) -> Path:
    return _seeded_db(_template_db, tmp_path, seed_treatment)


@pytest.fixture()
def melted_db(tmp_path: Path, _template_db: Path) -> Path:
    return _seeded_db(_template_db, tmp_path, lambda store: seed_foundry(store, melt_heat=True))
