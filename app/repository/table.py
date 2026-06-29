from typing import Annotated

import falkordb
from falkordb_orm import Repository
from fastapi import Depends

from app.db import get_graph
from app.models.table import TableNode


def get_table_repo(graph: falkordb.Graph = Depends(get_graph)) -> Repository[TableNode]:
    return Repository(graph, TableNode)


TableRepo = Annotated[Repository[TableNode], Depends(get_table_repo)]
