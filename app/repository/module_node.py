from typing import Annotated

import falkordb
from falkordb_orm import Repository
from fastapi import Depends

from app.db import get_graph
from app.models.module_node import ModuleNode


def get_module_repo(
    graph: falkordb.Graph = Depends(get_graph),
) -> Repository[ModuleNode]:
    return Repository(graph, ModuleNode)


ModuleRepo = Annotated[Repository[ModuleNode], Depends(get_module_repo)]
