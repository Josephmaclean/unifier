from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple


class ParsedLibrary(NamedTuple):
    name: str
    version: str
    ecosystem: str
    is_direct: bool
    depends_on: list[str]


_VERSION_NORMALISE_RE = re.compile(r"[^0-9a-zA-Z._-]")


def parse_poetry_lock(path: Path) -> list[ParsedLibrary]:
    """Parse poetry.lock and return all packages with their direct/transitive status."""
    try:
        import tomllib  # Python 3.11+
    except ImportError:
        import tomli as tomllib  # type: ignore[import-not-found,no-redef]

    data = tomllib.loads(path.read_text(encoding="utf-8"))
    packages = data.get("package", [])

    # Collect all package names so we can resolve transitive deps
    all_names = {p["name"] for p in packages}

    results: list[ParsedLibrary] = []
    for pkg in packages:
        name = pkg["name"]
        version = str(pkg.get("version", "unknown"))
        category = pkg.get("category", "main")
        is_direct = category in ("main", "dev")
        raw_deps = pkg.get("dependencies", {})
        dep_names = [d for d in raw_deps if d in all_names]
        results.append(
            ParsedLibrary(
                name=name,
                version=version,
                ecosystem="pip",
                is_direct=is_direct,
                depends_on=dep_names,
            )
        )
    return results
