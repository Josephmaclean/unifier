from pathlib import Path

import pytest

from app.ingestion.code.adapters.base import ParsedFile
from app.ingestion.code.adapters.python import PythonAdapter


@pytest.fixture()
def adapter() -> PythonAdapter:
    return PythonAdapter()


def _parse(adp: PythonAdapter, source: str, tmp_path: Path) -> ParsedFile:
    p = tmp_path / "sample.py"
    p.write_text(source, encoding="utf-8")
    return adp.parse(p, tmp_path)


def test_top_level_function(adapter: PythonAdapter, tmp_path: Path) -> None:
    result = _parse(adapter, "def foo(x: int) -> str:\n    return str(x)\n", tmp_path)
    assert len(result.functions) == 1
    fn = result.functions[0]
    assert fn.name == "foo"
    assert fn.qualified_name == "foo"
    assert fn.class_name is None
    assert fn.line_start == 1
    assert fn.line_end == 2
    assert "x: int" in fn.signature
    assert "def foo" in fn.source_code
    assert "return str(x)" in fn.source_code


def test_top_level_function_return_type_in_signature(
    adapter: PythonAdapter, tmp_path: Path
) -> None:
    result = _parse(adapter, "def bar() -> None:\n    pass\n", tmp_path)
    fn = result.functions[0]
    assert "-> None" in fn.signature


def test_class_with_methods(adapter: PythonAdapter, tmp_path: Path) -> None:
    source = (
        "class MyClass:\n"
        "    def __init__(self) -> None:\n"
        "        pass\n"
        "    def method(self, x: int) -> int:\n"
        "        return x\n"
    )
    result = _parse(adapter, source, tmp_path)
    assert len(result.classes) == 1
    cls = result.classes[0]
    assert cls.name == "MyClass"
    assert cls.line_start == 1
    assert cls.line_end == 5
    assert "class MyClass" in cls.source_code
    assert "def __init__" in cls.source_code

    method_names = {f.name for f in result.functions}
    assert method_names == {"__init__", "method"}
    for fn in result.functions:
        assert fn.class_name == "MyClass"
        assert fn.qualified_name.startswith("MyClass.")


def test_call_site_captured(adapter: PythonAdapter, tmp_path: Path) -> None:
    source = "def caller():\n    callee()\n\ndef callee():\n    pass\n"
    result = _parse(adapter, source, tmp_path)
    assert ("caller", "callee") in result.calls


def test_no_functions_or_classes(adapter: PythonAdapter, tmp_path: Path) -> None:
    result = _parse(adapter, "x = 1\ny = 2\n", tmp_path)
    assert result.functions == []
    assert result.classes == []
    assert result.calls == []


def test_file_path_stored_relative(adapter: PythonAdapter, tmp_path: Path) -> None:
    sub = tmp_path / "pkg"
    sub.mkdir()
    p = sub / "mod.py"
    p.write_text("def f(): pass\n", encoding="utf-8")
    result = adapter.parse(p, tmp_path)
    assert result.functions[0].file == "pkg/mod.py"


def test_extensions(adapter: PythonAdapter) -> None:
    assert ".py" in adapter.extensions()


def test_method_call_captured(adapter: PythonAdapter, tmp_path: Path) -> None:
    source = (
        "class A:\n    def run(self):\n        helper()\n\ndef helper():\n    pass\n"
    )
    result = _parse(adapter, source, tmp_path)
    caller_names = {c[0] for c in result.calls}
    assert "A.run" in caller_names


def test_decorated_method(adapter: PythonAdapter, tmp_path: Path) -> None:
    source = "class B:\n    @staticmethod\n    def static_fn():\n        pass\n"
    result = _parse(adapter, source, tmp_path)
    assert any(f.name == "static_fn" and f.class_name == "B" for f in result.functions)
