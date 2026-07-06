from __future__ import annotations

import re
from pathlib import Path

from app.ingestion.manifest.poetry import ParsedLibrary

_PIN_RE = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s;]+)")


def parse_requirements_txt(path: Path) -> list[ParsedLibrary]:
    """Parse a pinned requirements.txt (name==version lines only)."""
    results: list[ParsedLibrary] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "-")):
            continue
        m = _PIN_RE.match(line)
        if m:
            results.append(
                ParsedLibrary(
                    name=m.group(1),
                    version=m.group(2),
                    ecosystem="pip",
                    is_direct=True,
                    depends_on=[],
                )
            )
    return results
