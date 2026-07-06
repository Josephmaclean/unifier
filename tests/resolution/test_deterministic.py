from app.resolution.deterministic import NodePair, resolve_deterministic


def _pair(a_name: str, b_name: str, a_id: int = 1, b_id: int = 2) -> NodePair:
    return NodePair(
        node_a_id=a_id,
        node_a_label="Service",
        node_a_props={"name": a_name},
        node_b_id=b_id,
        node_b_label="Service",
        node_b_props={"name": b_name},
    )


def test_exact_tag_match_resolves() -> None:
    pair = _pair("orders-service", "orders-svc")
    tags = {"k8s-label": "app=orders-service"}
    merged, _ = resolve_deterministic([pair], tags)
    assert len(merged) == 1
    assert merged[0].confidence == 1.0
    assert "tag" in merged[0].evidence


def test_naming_convention_strips_suffix() -> None:
    pair = _pair("payments-api", "payments-service")
    merged, _ = resolve_deterministic([pair], {})
    assert len(merged) == 1
    assert merged[0].confidence == 0.9


def test_shared_identifier_resolves() -> None:
    pair = NodePair(
        node_a_id=1,
        node_a_label="Resource",
        node_a_props={"identifier": "my-bucket"},
        node_b_id=2,
        node_b_label="Resource",
        node_b_props={"identifier": "my-bucket"},
    )
    merged, _ = resolve_deterministic([pair], {})
    assert len(merged) == 1
    assert merged[0].confidence == 1.0
    assert "identifier" in merged[0].evidence


def test_unmatched_pair_goes_to_residual() -> None:
    pair = _pair("alpha-svc", "totally-different-name")
    merged, unresolved = resolve_deterministic([pair], {})
    assert not merged
    assert len(unresolved) == 1


def test_empty_input() -> None:
    merged, unresolved = resolve_deterministic([], {})
    assert not merged
    assert not unresolved


def test_multiple_pairs_mixed() -> None:
    pairs = [
        _pair("payments-api", "payments-service", 1, 2),
        _pair("foo", "bar", 3, 4),
    ]
    merged, unresolved = resolve_deterministic(pairs, {})
    assert len(merged) == 1
    assert len(unresolved) == 1
