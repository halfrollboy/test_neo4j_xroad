from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID, uuid4

from neo4j.graph import Node, Relationship

from app.database import Neo4jDatabase
from app.models.product import (
    IncludedProductLink,
    Product,
    ProductCreate,
    ProductUpdate,
)


def _coerce_dt(value: Any) -> Any:
    # Neo4j returns neo4j.time.DateTime; convert to Python datetime.
    if hasattr(value, "to_native"):
        return value.to_native()
    return value


def _product_from_node(node: Node) -> Product:
    data = dict(node)
    data["id"] = UUID(str(data["id"]))
    created_at = _coerce_dt(data.get("created_at")) or datetime.utcnow()
    updated_at = _coerce_dt(data.get("updated_at")) or created_at
    data["created_at"] = created_at
    data["updated_at"] = updated_at
    return Product.model_validate(data)


async def create_product(db: Neo4jDatabase, payload: ProductCreate) -> Product:
    product_id = uuid4()
    query = """
    CREATE (p:Product {
      id: $id,
      name: $name,
      description: $description,
      unit_price: $unit_price,
      currency: $currency,
      category: $category,
      sku: $sku,
      created_at: datetime(),
      updated_at: datetime()
    })
    RETURN p
    """
    params = {
        "id": str(product_id),
        **payload.model_dump(),
    }
    async with db.session() as session:
        result = await session.run(query, params)
        record = await result.single()
        if not record:
            raise ValueError("Failed to create product")
        return _product_from_node(record["p"])


async def get_product(db: Neo4jDatabase, product_id: UUID) -> Product:
    query = "MATCH (p:Product {id: $id}) RETURN p"
    async with db.session() as session:
        result = await session.run(query, {"id": str(product_id)})
        record = await result.single()
        if not record:
            raise KeyError("Product not found")
        return _product_from_node(record["p"])


async def list_products(
    db: Neo4jDatabase,
    *,
    search: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Product]:
    query = """
    MATCH (p:Product)
    WHERE ($search IS NULL OR toLower(p.name) CONTAINS toLower($search))
      AND ($category IS NULL OR p.category = $category)
    RETURN p
    ORDER BY p.updated_at DESC
    SKIP $offset
    LIMIT $limit
    """
    params = {
        "search": search,
        "category": category,
        "limit": limit,
        "offset": offset,
    }
    async with db.session() as session:
        result = await session.run(query, params)
        records = [record async for record in result]
    return [_product_from_node(r["p"]) for r in records]


async def update_product(
    db: Neo4jDatabase,
    product_id: UUID,
    payload: ProductUpdate,
) -> Product:
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    query = """
    MATCH (p:Product {id: $id})
    SET p += $updates,
        p.updated_at = datetime()
    RETURN p
    """
    async with db.session() as session:
        result = await session.run(
            query,
            {"id": str(product_id), "updates": updates},
        )
        record = await result.single()
        if not record:
            raise KeyError("Product not found")
        return _product_from_node(record["p"])


async def delete_product(db: Neo4jDatabase, product_id: UUID) -> bool:
    query = """
    MATCH (p:Product {id: $id})
    DETACH DELETE p
    RETURN count(*) AS deleted
    """
    async with db.session() as session:
        result = await session.run(query, {"id": str(product_id)})
        record = await result.single()
        return bool(record and record["deleted"])


async def add_sub_product(
    db: Neo4jDatabase,
    *,
    parent_id: UUID,
    child_id: UUID,
    quantity: int = 1,
    is_optional: bool = False,
) -> IncludedProductLink:
    query = """
    MATCH (parent:Product {id: $parent_id})
    MATCH (child:Product {id: $child_id})
    MERGE (parent)-[r:INCLUDES]->(child)
    SET r.quantity = $quantity,
        r.is_optional = $is_optional
    RETURN r
    """
    params = {
        "parent_id": str(parent_id),
        "child_id": str(child_id),
        "quantity": int(quantity),
        "is_optional": bool(is_optional),
    }
    async with db.session() as session:
        result = await session.run(query, params)
        record = await result.single()
        if not record:
            raise KeyError("Parent/child product not found")
        rel: Relationship = record["r"]
        rel_props = dict(rel)
    return IncludedProductLink(
        parent_id=parent_id,
        child_id=child_id,
        quantity=int(rel_props.get("quantity") or quantity),
        is_optional=bool(rel_props.get("is_optional") or is_optional),
    )


async def remove_sub_product(
    db: Neo4jDatabase,
    *,
    parent_id: UUID,
    child_id: UUID,
) -> bool:
    query = """
    MATCH (:Product {id: $parent_id})-[r:INCLUDES]->(:Product {id: $child_id})
    DELETE r
    RETURN count(r) AS deleted
    """
    async with db.session() as session:
        result = await session.run(
            query,
            {
                "parent_id": str(parent_id),
                "child_id": str(child_id),
            },
        )
        record = await result.single()
        return bool(record and record["deleted"])


async def add_similar_product(
    db: Neo4jDatabase,
    *,
    product_id: UUID,
    similar_id: UUID,
    score: float = 1.0,
) -> bool:
    query = """
    MATCH (p:Product {id: $product_id})
    MATCH (s:Product {id: $similar_id})
    MERGE (p)-[r:SIMILAR_TO]->(s)
    SET r.relevance_score = $score
    MERGE (s)-[r2:SIMILAR_TO]->(p)
    SET r2.relevance_score = $score
    RETURN p, s
    """
    params = {
        "product_id": str(product_id),
        "similar_id": str(similar_id),
        "score": float(score),
    }
    async with db.session() as session:
        result = await session.run(query, params)
        record = await result.single()
        return bool(record)


async def list_included_products(
    db: Neo4jDatabase, *, parent_id: UUID
) -> list[tuple[IncludedProductLink, Product]]:
    query = """
    MATCH (p:Product {id: $id})-[r:INCLUDES]->(c:Product)
    RETURN r, c
    ORDER BY c.name ASC
    """
    async with db.session() as session:
        result = await session.run(query, {"id": str(parent_id)})
        records = [record async for record in result]

    out: list[tuple[IncludedProductLink, Product]] = []
    for rec in records:
        rel: Relationship = rec["r"]
        child: Node = rec["c"]
        props = dict(rel)
        link = IncludedProductLink(
            parent_id=parent_id,
            child_id=UUID(str(dict(child)["id"])),
            quantity=int(props.get("quantity") or 1),
            is_optional=bool(props.get("is_optional") or False),
        )
        out.append((link, _product_from_node(child)))
    return out


async def list_similar_products(
    db: Neo4jDatabase,
    *,
    product_id: UUID,
) -> list[Product]:
    query = """
    MATCH (:Product {id: $id})-[r:SIMILAR_TO]->(s:Product)
    RETURN s
    ORDER BY coalesce(r.relevance_score, 0) DESC, s.name ASC
    """
    async with db.session() as session:
        result = await session.run(query, {"id": str(product_id)})
        records = [record async for record in result]
    return [_product_from_node(r["s"]) for r in records]


async def product_total_cost(db: Neo4jDatabase, *, product_id: UUID) -> int:
    # NOTE: If the graph has multiple paths to the same node, the cost is summed per path.
    query = """
    MATCH path = (p:Product {id: $id})-[:INCLUDES*0..]->(sub:Product)
    WITH sub,
         reduce(qty = 1, r IN relationships(path) | qty * coalesce(r.quantity, 1))
         AS totalQty
    RETURN sum(sub.unit_price * totalQty) AS totalCost
    """
    async with db.session() as session:
        result = await session.run(query, {"id": str(product_id)})
        record = await result.single()
        if not record or record["totalCost"] is None:
            raise KeyError("Product not found")
        return int(record["totalCost"])
