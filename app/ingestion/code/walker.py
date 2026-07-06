import subprocess  # nosec B404
from pathlib import Path


def walk_repo(repo_root: Path, extensions: frozenset[str]) -> list[Path]:
    """Return git-tracked files whose suffix is in *extensions*."""
    result = subprocess.run(  # nosec B603 B607
        ["git", "ls-files"],  # nosec B603 B607
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    paths: list[Path] = []
    for line in result.stdout.splitlines():
        if not line:
            continue
        path = repo_root / line
        if path.suffix in extensions:
            paths.append(path)
    return paths
