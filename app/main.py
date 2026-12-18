"""Fábrica da API, inicialização do banco e tratamento de erros."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import Settings
from app.database import initialize
from app.repository import Conflict, NotFound
from app.routers import auth, products


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        initialize(settings.db_path)
        yield

    app = FastAPI(
        title="StockFlow API",
        description="API de estoque: cadastro, movimentações e indicadores.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.include_router(auth.router)
    app.include_router(products.router)

    @app.exception_handler(NotFound)
    async def not_found(request: Request, exc: NotFound):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(Conflict)
    async def conflict(request: Request, exc: Conflict):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.get("/health", tags=["Sistema"])
    def health():
        return {"status": "ok"}

    return app
