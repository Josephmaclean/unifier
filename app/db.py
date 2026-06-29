from typing import Annotated

import falkordb
from fastapi import Depends, Request

from app.settings import settings


def connect(host: str, port: int) -> falkordb.FalkorDB:
    return falkordb.FalkorDB(host=host, port=port)


def get_db(request: Request) -> falkordb.FalkorDB:
    return request.app.state.db


def get_graph(request: Request) -> falkordb.Graph:
    return request.app.state.db.select_graph(settings.database.graph)


DB = Annotated[falkordb.FalkorDB, Depends(get_db)]
Graph = Annotated[falkordb.Graph, Depends(get_graph)]
