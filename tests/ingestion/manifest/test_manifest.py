from pathlib import Path
from unittest.mock import MagicMock, patch


from app.ingestion.manifest import ingest_manifest
from app.ingestion.manifest.detector import detect_lockfile
from app.ingestion.manifest.poetry import parse_poetry_lock
from app.ingestion.manifest.requirements import parse_requirements_txt
from app.models.library import LibraryNode
from app.models.service import ServiceNode

FIXTURES = Path(__file__).parent.parent.parent / "fixtures"


# ---------------------------------------------------------------------------
# Detector
# ---------------------------------------------------------------------------


def test_detect_poetry_lock(tmp_path: Path) -> None:
    (tmp_path / "poetry.lock").write_text("", encoding="utf-8")
    result = detect_lockfile(tmp_path)
    assert result is not None
    assert result[0] == "poetry.lock"


def test_detect_uv_lock_preferred_over_poetry(tmp_path: Path) -> None:
    (tmp_path / "poetry.lock").write_text("", encoding="utf-8")
    (tmp_path / "uv.lock").write_text("", encoding="utf-8")
    result = detect_lockfile(tmp_path)
    assert result is not None
    assert result[0] == "uv.lock"


def test_detect_returns_none_when_no_lockfile(tmp_path: Path) -> None:
    assert detect_lockfile(tmp_path) is None


# ---------------------------------------------------------------------------
# poetry.lock parser
# ---------------------------------------------------------------------------


def test_parse_poetry_lock_returns_libraries() -> None:
    libs = parse_poetry_lock(FIXTURES / "poetry.lock")
    names = {lib.name for lib in libs}
    assert "requests" in names
    assert "urllib3" in names
    assert "certifi" in names


def test_parse_poetry_lock_versions() -> None:
    libs = parse_poetry_lock(FIXTURES / "poetry.lock")
    reqs = next(lib for lib in libs if lib.name == "requests")
    assert reqs.version == "2.31.0"
    assert reqs.ecosystem == "pip"


def test_parse_poetry_lock_transitive_deps() -> None:
    libs = parse_poetry_lock(FIXTURES / "poetry.lock")
    reqs = next(lib for lib in libs if lib.name == "requests")
    assert "urllib3" in reqs.depends_on
    assert "certifi" in reqs.depends_on


# ---------------------------------------------------------------------------
# requirements.txt parser
# ---------------------------------------------------------------------------


def test_parse_requirements_txt() -> None:
    libs = parse_requirements_txt(FIXTURES / "requirements.txt")
    names = {lib.name for lib in libs}
    assert "requests" in names
    assert "urllib3" in names
    assert "certifi" in names


def test_parse_requirements_txt_ignores_comments_and_flags() -> None:
    libs = parse_requirements_txt(FIXTURES / "requirements.txt")
    assert all("==" in f"{lib.name}=={lib.version}" for lib in libs)
    assert len(libs) == 3


# ---------------------------------------------------------------------------
# ingest_manifest
# ---------------------------------------------------------------------------


def _make_service() -> ServiceNode:
    svc = ServiceNode(  # type: ignore[call-arg]
        url="https://github.com/acme/svc",
        name="svc",
        language="python",
    )
    svc.id = 1
    return svc


def _make_graph() -> MagicMock:
    g = MagicMock()
    g.query.return_value = MagicMock(result_set=[[1]])
    return g


def test_ingest_manifest_no_lockfile(tmp_path: Path) -> None:
    result = ingest_manifest(tmp_path, _make_service(), _make_graph())
    assert not result


def test_ingest_manifest_with_requirements(tmp_path: Path) -> None:
    (tmp_path / "requirements.txt").write_text(
        "flask==3.0.0\nwerkzeug==3.0.1\n", encoding="utf-8"
    )
    graph = _make_graph()
    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo = MagicMock()
    mock_repo.save.side_effect = auto_save
    mock_repo.find_by_name.return_value = []

    with patch("app.ingestion.manifest.Repository", return_value=mock_repo):
        result = ingest_manifest(tmp_path, _make_service(), graph)

    assert len(result) == 2
    saved_names = {
        call.args[0].name
        for call in mock_repo.save.call_args_list
        if isinstance(call.args[0], LibraryNode)
    }
    assert "flask" in saved_names
    assert "werkzeug" in saved_names


def test_ingest_manifest_writes_depends_on_edges(tmp_path: Path) -> None:
    (tmp_path / "requirements.txt").write_text("flask==3.0.0\n", encoding="utf-8")
    graph = _make_graph()

    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo = MagicMock()
    mock_repo.save.side_effect = auto_save
    mock_repo.find_by_name.return_value = []

    with patch("app.ingestion.manifest.Repository", return_value=mock_repo):
        ingest_manifest(tmp_path, _make_service(), graph)

    deps_calls = [
        c
        for c in graph.query.call_args_list
        if isinstance(c.args[0], str) and "DEPENDS_ON" in c.args[0]
    ]
    assert len(deps_calls) >= 1
