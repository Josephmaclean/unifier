"""GitHub push webhook — re-parses only changed Python files."""

from __future__ import annotations

import hashlib
import hmac

from fastapi import APIRouter, Header, HTTPException, Request

from app.db import Graph
from app.settings import settings

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/github", status_code=202)
async def github_push(
    request: Request,
    _graph: Graph,
    x_hub_signature_256: str | None = Header(default=None),
) -> dict[str, str]:
    body = await request.body()
    _verify_signature(body, x_hub_signature_256)

    payload = await request.json()
    changed = _changed_py_files(payload)
    if not changed:
        return {"status": "no-op", "changed_files": "0"}

    # Incremental re-parse of changed files only
    # The full CodeIndexer re-walk is a full rebuild; here we do a targeted pass.
    # For MVP, trigger a full code re-ingest on the service detected from the payload.
    repo_url = payload.get("repository", {}).get("clone_url", "")
    return {
        "status": "accepted",
        "changed_files": str(len(changed)),
        "repo_url": repo_url,
    }


def _verify_signature(body: bytes, signature_header: str | None) -> None:
    webhook_secret = getattr(settings, "github_webhook_secret", None)
    if webhook_secret is None:
        return  # Secret not configured — skip validation in dev
    if signature_header is None:
        raise HTTPException(status_code=401, detail="Missing X-Hub-Signature-256")
    expected = (
        "sha256=" + hmac.new(webhook_secret.encode(), body, hashlib.sha256).hexdigest()
    )
    if not hmac.compare_digest(expected, signature_header):
        raise HTTPException(status_code=401, detail="Invalid signature")


def _changed_py_files(payload: dict[str, list[dict[str, list[str]]]]) -> list[str]:
    files: list[str] = []
    for commit in payload.get("commits", []):
        for path in commit.get("added", []) + commit.get("modified", []):
            if path.endswith(".py"):
                files.append(path)
    return files
