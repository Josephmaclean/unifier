from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.ingestion.code.indexer import CodeIndexer, _find_by_name
from app.models.function import FunctionNode
from app.models.service import ServiceNode


def _make_graph() -> MagicMock:
    """Return a minimal FalkorDB graph mock."""
    g = MagicMock()
    # _upsert_service queries id(s) as result_set[0][0]; _persist_id and cleanup return nothing
    g.query.return_value = MagicMock(result_set=[[1]])
    return g


def _id_counter() -> object:
    count = 0

    def _save(entity: object) -> object:
        nonlocal count
        count += 1
        entity.id = count  # type: ignore[attr-defined]
        return entity

    return _save


@pytest.fixture()
def graph() -> MagicMock:
    return _make_graph()


def test_find_by_name_exact() -> None:
    fn = FunctionNode(name="foo", file="a.py", line_start=1, line_end=2)  # type: ignore[call-arg]
    fn.id = 1
    assert _find_by_name([fn], "foo") is fn


def test_find_by_name_dotted() -> None:
    fn = FunctionNode(name="bar", file="a.py", line_start=1, line_end=2)  # type: ignore[call-arg]
    fn.id = 1
    assert _find_by_name([fn], "obj.bar") is fn


def test_find_by_name_miss() -> None:
    fn = FunctionNode(name="baz", file="a.py", line_start=1, line_end=2)  # type: ignore[call-arg]
    fn.id = 1
    assert _find_by_name([fn], "missing") is None


def test_index_populates_service(tmp_path: Path) -> None:
    source = (
        "class MyService:\n"
        "    def process(self):\n"
        "        helper()\n"
        "\n"
        "def helper():\n"
        "    pass\n"
    )
    (tmp_path / "service.py").write_text(source, encoding="utf-8")

    # Patch walk_repo so it returns our temp file without needing a git repo
    with (
        patch("app.ingestion.code.indexer.walk_repo") as mock_walk,
        patch("app.ingestion.code.indexer.Repository") as mock_repo_cls,
    ):
        mock_walk.return_value = [tmp_path / "service.py"]

        # Each Repository instance gets a .save that assigns sequential IDs
        counter = {"n": 0}

        def auto_save(entity: object) -> object:
            counter["n"] += 1
            entity.id = counter["n"]  # type: ignore[attr-defined]
            return entity

        mock_repo = MagicMock()
        mock_repo.save.side_effect = auto_save
        mock_repo_cls.return_value = mock_repo

        g = _make_graph()
        indexer = CodeIndexer(g)
        svc = ServiceNode(
            url="https://github.com/org/svc", name="svc", language="python"
        )  # type: ignore[call-arg]
        result = indexer.index(tmp_path, svc)

    # Service is returned
    assert result is svc
    # Files, classes, functions, and the service itself were persisted via ORM
    saved_args = [call.args[0] for call in mock_repo.save.call_args_list]
    saved_types = {type(e).__name__ for e in saved_args}
    assert "ModuleNode" in saved_types
    assert "ClassNode" in saved_types
    assert "FunctionNode" in saved_types
    assert "ServiceNode" in saved_types


def _make_indexer_with_mock_embedder(
    tmp_path: Path, source: str
) -> tuple[MagicMock, MagicMock]:
    """Return (mock_repo, mock_embedder) with walk_repo patched."""
    (tmp_path / "mod.py").write_text(source, encoding="utf-8")

    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo = MagicMock()
    mock_repo.save.side_effect = auto_save

    mock_embedder = MagicMock()
    mock_embedder.embed.return_value = [[0.1, 0.2, 0.3]]

    return mock_repo, mock_embedder


def test_index_calls_embedder_for_functions(tmp_path: Path) -> None:
    source = "def foo():\n    pass\n"
    (tmp_path / "mod.py").write_text(source, encoding="utf-8")

    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_embedder = MagicMock()
    mock_embedder.embed.return_value = [[0.1, 0.2]]

    with (
        patch("app.ingestion.code.indexer.walk_repo") as mock_walk,
        patch("app.ingestion.code.indexer.Repository") as mock_repo_cls,
    ):
        mock_walk.return_value = [tmp_path / "mod.py"]
        mock_repo = MagicMock()
        mock_repo.save.side_effect = auto_save
        mock_repo_cls.return_value = mock_repo

        indexer = CodeIndexer(_make_graph(), embedder=mock_embedder)
        svc = ServiceNode(
            url="https://github.com/org/svc", name="svc", language="python"
        )  # type: ignore[call-arg]
        indexer.index(tmp_path, svc)

    mock_embedder.embed.assert_called()
    # Embedding should be stored on the FunctionNode
    saved_fns = [
        call.args[0]
        for call in mock_repo.save.call_args_list
        if isinstance(call.args[0], FunctionNode)
    ]
    assert any(fn.embedding is not None for fn in saved_fns)


def test_index_stores_line_pointers_on_nodes(tmp_path: Path) -> None:
    source = "def greet(name: str) -> str:\n    return f'hello {name}'\n"
    (tmp_path / "mod.py").write_text(source, encoding="utf-8")

    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    with (
        patch("app.ingestion.code.indexer.walk_repo") as mock_walk,
        patch("app.ingestion.code.indexer.Repository") as mock_repo_cls,
    ):
        mock_walk.return_value = [tmp_path / "mod.py"]
        mock_repo = MagicMock()
        mock_repo.save.side_effect = auto_save
        mock_repo_cls.return_value = mock_repo

        indexer = CodeIndexer(_make_graph())
        svc = ServiceNode(
            url="https://github.com/org/svc", name="svc", language="python"
        )  # type: ignore[call-arg]
        indexer.index(tmp_path, svc)

    saved_fns = [
        call.args[0]
        for call in mock_repo.save.call_args_list
        if isinstance(call.args[0], FunctionNode)
    ]
    assert saved_fns, "expected at least one FunctionNode saved"
    fn = saved_fns[0]
    assert fn.name == "greet"
    assert fn.file == "mod.py"
    assert fn.line_start == 1
    assert fn.line_end == 2
    assert not hasattr(fn, "source_code")


def test_embedder_receives_source_code_not_description(tmp_path: Path) -> None:
    source = "def compute():\n    return 42\n"
    (tmp_path / "mod.py").write_text(source, encoding="utf-8")

    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_embedder = MagicMock()
    mock_embedder.embed.return_value = [[0.1, 0.2]]

    with (
        patch("app.ingestion.code.indexer.walk_repo") as mock_walk,
        patch("app.ingestion.code.indexer.Repository") as mock_repo_cls,
    ):
        mock_walk.return_value = [tmp_path / "mod.py"]
        mock_repo = MagicMock()
        mock_repo.save.side_effect = auto_save
        mock_repo_cls.return_value = mock_repo

        indexer = CodeIndexer(_make_graph(), embedder=mock_embedder)
        svc = ServiceNode(
            url="https://github.com/org/svc", name="svc", language="python"
        )  # type: ignore[call-arg]
        indexer.index(tmp_path, svc)

    # The text passed to the embedder should be the actual source, not a synthetic description
    all_texts = [
        text for call in mock_embedder.embed.call_args_list for text in call.args[0]
    ]
    assert any("def compute" in t for t in all_texts)


def test_index_without_embedder_skips_embedding(tmp_path: Path) -> None:
    source = "def bar():\n    pass\n"
    (tmp_path / "mod.py").write_text(source, encoding="utf-8")

    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    with (
        patch("app.ingestion.code.indexer.walk_repo") as mock_walk,
        patch("app.ingestion.code.indexer.Repository") as mock_repo_cls,
    ):
        mock_walk.return_value = [tmp_path / "mod.py"]
        mock_repo = MagicMock()
        mock_repo.save.side_effect = auto_save
        mock_repo_cls.return_value = mock_repo

        indexer = CodeIndexer(_make_graph())  # no embedder
        svc = ServiceNode(
            url="https://github.com/org/svc", name="svc", language="python"
        )  # type: ignore[call-arg]
        indexer.index(tmp_path, svc)

    # All FunctionNodes should have no embedding
    saved_fns = [
        call.args[0]
        for call in mock_repo.save.call_args_list
        if isinstance(call.args[0], FunctionNode)
    ]
    assert all(fn.embedding is None for fn in saved_fns)
