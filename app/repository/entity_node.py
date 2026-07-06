from typing import Annotated

import falkordb
from falkordb_orm import Repository
from fastapi import Depends

from app.db import get_graph
from app.models.entity_node import EntityNode


def get_entity_repo(
    graph: falkordb.Graph = Depends(get_graph),
) -> Repository[EntityNode]:
    return Repository(graph, EntityNode)


EntityRepo = Annotated[Repository[EntityNode], Depends(get_entity_repo)]
