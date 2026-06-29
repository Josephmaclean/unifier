from typing import Annotated

import falkordb
from falkordb_orm import Repository
from fastapi import Depends

from app.db import get_graph
from app.models.function import FunctionNode


def get_function_repo(
    graph: falkordb.Graph = Depends(get_graph),
) -> Repository[FunctionNode]:
    return Repository(graph, FunctionNode)


FunctionRepo = Annotated[Repository[FunctionNode], Depends(get_function_repo)]
