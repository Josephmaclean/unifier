from typing import Annotated

import falkordb
from falkordb_orm import Repository
from fastapi import Depends

from app.db import get_graph
from app.models.file_node import FileNode


def get_file_repo(graph: falkordb.Graph = Depends(get_graph)) -> Repository[FileNode]:
    return Repository(graph, FileNode)


FileRepo = Annotated[Repository[FileNode], Depends(get_file_repo)]
