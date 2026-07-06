from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api import router
from app.db import connect
from app.models import apply_schema
from app.settings import settings

_FRONTEND_DIST = Path(__file__).parent.parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    application.state.db = connect(settings.database.host, settings.database.port)
    apply_schema(application.state.db.select_graph(settings.database.graph))
    yield
    application.state.db.connection.close()


app = FastAPI(title=settings.api.name, debug=settings.api.debug, lifespan=lifespan)

app.include_router(router)

if _FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=_FRONTEND_DIST, html=True), name="frontend")
