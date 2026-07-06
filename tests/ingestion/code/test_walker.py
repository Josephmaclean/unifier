from pathlib import Path
from unittest.mock import MagicMock, patch

from app.ingestion.code.walker import walk_repo


def test_walk_repo_filters_by_extension(tmp_path: Path) -> None:
    ls_output = "app/main.py\napp/settings.py\nREADME.md\npyproject.toml\n"
    mock_result = MagicMock()
    mock_result.stdout = ls_output

    with patch(
        "app.ingestion.code.walker.subprocess.run", return_value=mock_result
    ) as mock_run:
        result = walk_repo(tmp_path, frozenset({".py"}))

    mock_run.assert_called_once_with(
        ["git", "ls-files"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    assert len(result) == 2
    assert all(p.suffix == ".py" for p in result)
    assert tmp_path / "app/main.py" in result
    assert tmp_path / "app/settings.py" in result


def test_walk_repo_empty_repo(tmp_path: Path) -> None:
    mock_result = MagicMock()
    mock_result.stdout = ""

    with patch("app.ingestion.code.walker.subprocess.run", return_value=mock_result):
        result = walk_repo(tmp_path, frozenset({".py"}))

    assert not result


def test_walk_repo_no_matching_extension(tmp_path: Path) -> None:
    mock_result = MagicMock()
    mock_result.stdout = "Makefile\nREADME.md\n"

    with patch("app.ingestion.code.walker.subprocess.run", return_value=mock_result):
        result = walk_repo(tmp_path, frozenset({".py"}))

    assert not result


def test_walk_repo_multiple_extensions(tmp_path: Path) -> None:
    mock_result = MagicMock()
    mock_result.stdout = "a.py\nb.js\nc.ts\nd.md\n"

    with patch("app.ingestion.code.walker.subprocess.run", return_value=mock_result):
        result = walk_repo(tmp_path, frozenset({".py", ".ts"}))

    suffixes = {p.suffix for p in result}
    assert suffixes == {".py", ".ts"}
    assert len(result) == 2
