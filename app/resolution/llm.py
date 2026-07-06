from __future__ import annotations

import json

import anthropic
from anthropic.types import TextBlock

from app.resolution.deterministic import MergeOp, NodePair
from app.settings import settings

_SYSTEM = (
    "You are an entity resolution expert for a software dependency graph. "
    "Given two nodes from a graph (each with a label and properties), decide if they "
    "refer to the same real-world entity. "
    "Respond ONLY with a JSON object: "
    '{"match": true|false, "confidence": 0.0-1.0, "evidence": "short explanation"}'
)

_HIGH_CONFIDENCE = 0.85
_LOW_CONFIDENCE = 0.5


def resolve_residual(
    pairs: list[NodePair],
) -> tuple[list[MergeOp], list[NodePair]]:
    """
    Pass 2 — LLM-assisted resolution for pairs that didn't resolve deterministically.

    Returns (auto_merge_ops, needs_human_review_pairs).
    Auto-merges when confidence > 0.85. Discards when confidence < 0.5.
    Queues 0.5–0.85 for human review (returned as second element).
    """
    if not pairs:
        return [], []

    api_key = settings.anthropic.api_key
    if api_key is None:
        return [], pairs

    client = anthropic.Anthropic(api_key=api_key.get_secret_value())
    merge_ops: list[MergeOp] = []
    for_review: list[NodePair] = []

    for pair in pairs:
        result = _query_llm(client, pair)
        if result is None:
            for_review.append(pair)
            continue
        match, confidence, evidence = result
        if not match or confidence < _LOW_CONFIDENCE:
            continue
        if confidence >= _HIGH_CONFIDENCE:
            merge_ops.append(
                MergeOp(
                    keep_id=pair.node_a_id,
                    merge_id=pair.node_b_id,
                    confidence=confidence,
                    evidence=evidence,
                )
            )
        else:
            for_review.append(pair)

    return merge_ops, for_review


def _query_llm(
    client: anthropic.Anthropic,
    pair: NodePair,
) -> tuple[bool, float, str] | None:
    prompt = (
        f"Node A — label: {pair.node_a_label}, properties: {json.dumps(pair.node_a_props)}\n"
        f"Node B — label: {pair.node_b_label}, properties: {json.dumps(pair.node_b_props)}\n"
        "Are these the same entity?"
    )
    try:
        msg = client.messages.create(
            model=settings.anthropic.model,
            max_tokens=256,
            system=_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
        text_block = next((b for b in msg.content if isinstance(b, TextBlock)), None)
        if text_block is None:
            return None
        data = json.loads(text_block.text.strip())
        return bool(data["match"]), float(data["confidence"]), str(data["evidence"])
    except anthropic.APIError, json.JSONDecodeError, KeyError, IndexError:
        return None
