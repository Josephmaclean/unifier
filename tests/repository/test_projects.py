from __future__ import annotations

from unittest.mock import MagicMock

from app.repository.projects import ProjectStats, _get_stats


def _make_graph(lib_row: list[int], func_row: list[int]) -> MagicMock:
    graph = MagicMock()
    lib_result = MagicMock()
    lib_result.result_set = [lib_row] if lib_row else []
    func_result = MagicMock()
    func_result.result_set = [func_row] if func_row else []
    graph.query.side_effect = [lib_result, func_result]
    return graph


class TestGetStats:
    def test_library_and_vuln_counts(self) -> None:
        graph = _make_graph([10, 3], [5, 2])
        stats = _get_stats(graph, "my-svc")
        assert stats.library_count == 10
        assert stats.vuln_count == 3

    def test_function_and_module_counts(self) -> None:
        graph = _make_graph([0, 0], [5, 3])
        stats = _get_stats(graph, "my-svc")
        assert stats.function_count == 5
        assert stats.module_count == 3

    def test_function_count_uses_defines_function(self) -> None:
        graph = _make_graph([], [])
        _get_stats(graph, "my-svc")
        all_queries = [call.args[0] for call in graph.query.call_args_list]
        func_query = all_queries[1]
        assert "DEFINES_FUNCTION" in func_query
        assert "DEFINED_IN" not in func_query

    def test_empty_result_set_returns_zero_stats(self) -> None:
        graph = MagicMock()
        empty = MagicMock()
        empty.result_set = []
        graph.query.return_value = empty
        stats = _get_stats(graph, "nonexistent")
        assert stats == ProjectStats()
