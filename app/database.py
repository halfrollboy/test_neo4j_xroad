from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, AsyncIterator, Optional

from neo4j import AsyncDriver, AsyncGraphDatabase, AsyncSession

from app.config import Settings, settings


@dataclass(frozen=True)
class Neo4jDatabase:
    driver: AsyncDriver
    database: Optional[str] = None

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        session = self.driver.session(database=self.database)
        try:
            yield session
        finally:
            await session.close()

    async def close(self) -> None:
        await self.driver.close()


_db: Optional[Neo4jDatabase] = None


def create_driver(cfg: Settings) -> AsyncDriver:
    return AsyncGraphDatabase.driver(
        cfg.neo4j_uri,
        auth=(cfg.neo4j_user, cfg.neo4j_password),
    )


async def get_db() -> Neo4jDatabase:
    global _db
    if _db is None:
        driver = create_driver(settings)
        _db = Neo4jDatabase(driver=driver, database=settings.neo4j_database or None)
    return _db


async def init_constraints_and_indexes(db: Neo4jDatabase) -> None:
    """
    Create minimal constraints/indexes. Safe to call multiple times.
    """
    statements: list[str] = [
        "CREATE CONSTRAINT product_id_unique IF NOT EXISTS FOR (p:Product) REQUIRE p.id IS UNIQUE",
        "CREATE INDEX product_name_idx IF NOT EXISTS FOR (p:Product) ON (p.name)",
        "CREATE INDEX product_category_idx IF NOT EXISTS FOR (p:Product) ON (p.category)",
        "CREATE CONSTRAINT receipt_id_unique IF NOT EXISTS FOR (r:Receipt) REQUIRE r.id IS UNIQUE",
        "CREATE INDEX receipt_created_at_idx IF NOT EXISTS FOR (r:Receipt) ON (r.created_at)",
        "CREATE INDEX receipt_status_idx IF NOT EXISTS FOR (r:Receipt) ON (r.status)",
    ]
    async with db.session() as session:
        for stmt in statements:
            result = await session.run(stmt)
            await result.consume()


async def run_cypher(
    db: Neo4jDatabase,
    query: str,
    params: Optional[dict[str, Any]] = None,
) -> list[dict[str, Any]]:
    async with db.session() as session:
        result = await session.run(query, params or {})
        return [record.data() async for record in result]

