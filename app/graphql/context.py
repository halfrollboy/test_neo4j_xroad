from __future__ import annotations

from typing import TypedDict

from app.database import Neo4jDatabase


class GraphQLContext(TypedDict):
    db: Neo4jDatabase
