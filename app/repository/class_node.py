from typing import Annotated

import falkordb
from falkordb_orm import Repository
from fastapi import Depends

from app.db import get_graph
from app.models.class_node import ClassNode


def get_class_repo(graph: falkordb.Graph = Depends(get_graph)) -> Repository[ClassNode]:
    return Repository(graph, ClassNode)


ClassRepo = Annotated[Repository[ClassNode], Depends(get_class_repo)]
