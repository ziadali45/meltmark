"""Injected configuration. The domain layer never reads the environment;
the CLI builds a Config and passes it down."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    db_path: Path
    actor: str | None = None
    json_output: bool = False
    log_level: str = "WARNING"
