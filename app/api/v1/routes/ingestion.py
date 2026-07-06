from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.db import Graph
from app.ingestion.code.embedder import CodeEmbedder
from app.ingestion.code.indexer import CodeIndexer
from app.models.service import ServiceNode
from app.schema.ingestion import IndexRequest, IndexResponse
from app.settings import settings

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


@router.post("/index", status_code=201)
async def index_repo(request: IndexRequest, graph: Graph) -> IndexResponse:
    repo_path = Path(request.repo_path)
    if not repo_path.is_dir():
        raise HTTPException(
            status_code=422, detail="repo_path does not exist or is not a directory"
        )

    service = ServiceNode(  # type: ignore[call-arg]
        url=str(request.repo_url),
        name=request.service_name,
        language=request.language,
        healthcheck=request.healthcheck,
    )

    cfg = settings.models.code_embedding
    embedder = CodeEmbedder(cfg) if cfg is not None else None

    indexer = CodeIndexer(graph, embedder=embedder)
    saved = indexer.index(repo_path, service)

    files = saved.files or []
    functions_count = sum(len(f.functions or []) for f in files)
    classes_count = sum(len(f.classes or []) for f in files)

    return IndexResponse(
        service_id=saved.id or 0,
        repo_url=str(request.repo_url),
        files_indexed=len(files),
        functions_indexed=functions_count,
        classes_indexed=classes_count,
        embeddings_generated=embedder is not None,
    )
