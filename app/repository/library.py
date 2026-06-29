from typing import Annotated

import falkordb
from falkordb_orm import Repository
from fastapi import Depends

from app.db import get_graph
from app.models.library import LibraryNode


def get_library_repo(
    graph: falkordb.Graph = Depends(get_graph),
) -> Repository[LibraryNode]:
    return Repository(graph, LibraryNode)


LibraryRepo = Annotated[Repository[LibraryNode], Depends(get_library_repo)]
