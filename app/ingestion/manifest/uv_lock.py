from __future__ import annotations

from pathlib import Path

from app.ingestion.manifest.poetry import ParsedLibrary


def parse_uv_lock(path: Path) -> list[ParsedLibrary]:
    """Parse uv.lock (TOML format) and return all packages."""
    try:
        import tomllib
    except ImportError:
        import tomli as tomllib  # type: ignore[import-not-found,no-redef]

    data = tomllib.loads(path.read_text(encoding="utf-8"))
    packages = data.get("package", [])
    all_names = {p["name"] for p in packages}

    results: list[ParsedLibrary] = []
    for pkg in packages:
        name = pkg["name"]
        version = str(pkg.get("version", "unknown"))
        raw_deps = pkg.get("dependencies", [])
        # uv.lock deps can be list[str] or list[{name: ...}]
        dep_names: list[str] = []
        for dep in raw_deps:
            dep_name = dep if isinstance(dep, str) else dep.get("name", "")
            if dep_name in all_names:
                dep_names.append(dep_name)
        results.append(
            ParsedLibrary(
                name=name,
                version=version,
                ecosystem="pip",
                is_direct=True,
                depends_on=dep_names,
            )
        )
    return results
