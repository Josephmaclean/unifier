from typing import Annotated

import falkordb
from falkordb_orm import Repository
from fastapi import Depends

from app.db import get_graph
from app.models.service import ServiceNode


def get_service_repo(
    graph: falkordb.Graph = Depends(get_graph),
) -> Repository[ServiceNode]:
    return Repository(graph, ServiceNode)


ServiceRepo = Annotated[Repository[ServiceNode], Depends(get_service_repo)]
