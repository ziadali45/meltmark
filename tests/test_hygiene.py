import subprocess
from pathlib import Path

import meltmark

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN = {"STATE.md", "TODO.md", "PLAN.md", "NOTES.md", "SCRATCH.md", ".env"}


def tracked() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return out.stdout.splitlines()


def test_no_internal_notes_tracked() -> None:
    names = {Path(p).name for p in tracked()}
    assert not (names & FORBIDDEN)
    assert not [p for p in tracked() if p.endswith((".db", ".log", ".pyc"))]


def test_version_single_source() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert f'version = "{meltmark.__version__}"' in pyproject
    changelog = (ROOT / "CHANGELOG.md").read_text()
    assert f"## {meltmark.__version__}" in changelog
