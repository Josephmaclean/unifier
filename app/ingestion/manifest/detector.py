from __future__ import annotations

from pathlib import Path
from typing import Literal

LockfileType = Literal[
    "uv.lock",
    "poetry.lock",
    "requirements.txt",
    "package-lock.json",
    "Cargo.lock",
    "go.sum",
]

_PRIORITY: list[LockfileType] = [
    "uv.lock",
    "poetry.lock",
    "requirements.txt",
    "package-lock.json",
    "Cargo.lock",
    "go.sum",
]


def detect_lockfile(repo_root: Path) -> tuple[LockfileType, Path] | None:
    """Return (lockfile_type, path) for the highest-priority lockfile found, or None."""
    for name in _PRIORITY:
        candidate = repo_root / name
        if candidate.is_file():
            return name, candidate
    return None
