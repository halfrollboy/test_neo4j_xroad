from __future__ import annotations

from app.database import Neo4jDatabase, get_db


async def db_dep() -> Neo4jDatabase:
    return await get_db()
