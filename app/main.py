from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.products import router as products_router
from app.api.receipts import router as receipts_router
from app.database import get_db, init_constraints_and_indexes


async def _verify_neo4j(db) -> None:
    async with db.session() as session:
        result = await session.run("RETURN 1 AS ok")
        await result.consume()


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = await get_db()
    await _verify_neo4j(db)
    await init_constraints_and_indexes(db)
    yield
    await db.close()


def create_app() -> FastAPI:
    app = FastAPI(title="XRoad Graph", version="0.1.0", lifespan=lifespan)

    app.include_router(products_router)
    app.include_router(receipts_router)

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return app


app = create_app()
