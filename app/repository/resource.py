from typing import Annotated

import falkordb
from falkordb_orm import Repository
from fastapi import Depends

from app.db import get_graph
from app.models.resource import ResourceNode


def get_resource_repo(
    graph: falkordb.Graph = Depends(get_graph),
) -> Repository[ResourceNode]:
    return Repository(graph, ResourceNode)


ResourceRepo = Annotated[Repository[ResourceNode], Depends(get_resource_repo)]
