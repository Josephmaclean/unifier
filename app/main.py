from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import router
from app.repository.connection import connect
from app.settings import settings


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    application.state.db = connect(settings.database.host, settings.database.port)
    yield
    application.state.db.connection.close()


app = FastAPI(title=settings.api.name, debug=settings.api.debug, lifespan=lifespan)

app.include_router(router)
