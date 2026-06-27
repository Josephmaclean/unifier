from typing import Annotated

import falkordb
from fastapi import Depends, Request


def connect(host: str, port: int) -> falkordb.FalkorDB:
    return falkordb.FalkorDB(host=host, port=port)


def get_db(request: Request) -> falkordb.FalkorDB:
    return request.app.state.db


DB = Annotated[falkordb.FalkorDB, Depends(get_db)]
